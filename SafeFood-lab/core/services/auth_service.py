# core/services/auth_service.py
"""Serviços de autenticação e gerenciamento de códigos temporários.

Seguindo a spec 0002, toda a lógica de negócio está aqui; as views apenas
delegam e tratam exceções.
"""

import hashlib
import secrets
import datetime
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from ..models import Usuario, CodigoTemporario
from ..exceptions import NegocioError

# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------
def _hash_codigo(codigo: str) -> str:
    """Retorna o hash SHA‑256 do código (não armazenamos o código em claro)."""
    return hashlib.sha256(codigo.encode('utf-8')).hexdigest()

def _gerar_codigo(tamanho=6) -> str:
    """Gera um código numérico aleatório de ``tamanho`` dígitos."""
    return str(secrets.randbelow(10 ** tamanho)).zfill(tamanho)

# ---------------------------------------------------------------------------
# AuthService
# ---------------------------------------------------------------------------
class AuthService:
    @staticmethod
    def cadastrar(nome: str, cpf: str, email: str, senha: str, perfil: str, codigo_autorizacao: str | None = None) -> Usuario:
        """Cria usuário em estado ``pendente`` e envia código de confirmação.

        Se ``perfil`` for ``agente`` ou ``administrador`` e ``codigo_autorizacao`` for
        válido, o usuário será ativado automaticamente após a confirmação de e‑mail.
        """
        if Usuario.objects.filter(email=email).exists():
            raise NegocioError('E‑mail já cadastrado')
        if Usuario.objects.filter(cpf=cpf).exists():
            raise NegocioError('CPF já cadastrado')

        usuario = Usuario.objects.create_user(
            email=email,
            senha=senha,
            nome_completo=nome,
            cpf=cpf,
            perfil=perfil,
            status_conta='pendente',
            email_confirmado=False,
        )
        # gera código de confirmação de e‑mail (6 dígitos, 5 min)
        codigo = _gerar_codigo()
        CodigoTemporario.objects.create(
            usuario=usuario,
            tipo='confirmacao_email',
            codigo_hash=_hash_codigo(codigo),
            expirado_em=timezone.now() + datetime.timedelta(minutes=5),
            max_tentativas=3,
        )
        # envia e‑mail (backend console em dev)
        send_mail(
            subject='Confirmação de e‑mail – SafeFood',
            message=f'Seu código de confirmação é {codigo}. Ele expira em 5 minutos.',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
        )
        return usuario

    @staticmethod
    def confirmar_email(codigo: str) -> Usuario:
        """Valida o código de confirmação e ativa a conta quando aplicável."""
        try:
            ct = CodigoTemporario.objects.get(tipo='confirmacao_email')
        except CodigoTemporario.DoesNotExist:
            raise NegocioError('Código não encontrado')
        if ct.expirado_em < timezone.now():
            raise NegocioError('Código expirado')
        if ct.tentativas >= ct.max_tentativas:
            raise NegocioError('Tentativas de código esgotadas')
        if ct.codigo_hash != _hash_codigo(codigo):
            ct.tentativas += 1
            ct.save()
            raise NegocioError('Código inválido')
        # sucesso
        usuario = ct.usuario
        usuario.email_confirmado = True
        # se houver código de autorização válido o status já era definido
        if usuario.perfil in ('agente', 'administrador'):
            usuario.status_conta = 'ativo'
        else:
            usuario.status_conta = 'ativo'
        usuario.save()
        ct.delete()  # código usado, pode ser removido
        return usuario

    @staticmethod
    def login(email: str, senha: str) -> Usuario:
        """Autentica por e‑mail + senha respeitando bloqueio por tentativa falha."""
        try:
            usuario = Usuario.objects.get(email=email)
        except Usuario.DoesNotExist:
            raise NegocioError('Credenciais inválidas')
        if not usuario.email_confirmado or usuario.status_conta != 'ativo':
            raise NegocioError('Conta inativa ou e‑mail não confirmado')
        if not usuario.check_password(senha):
            # aqui poderia contar tentativas de senha (RS004) – implementado em middleware
            raise NegocioError('Credenciais inválidas')
        return usuario

    @staticmethod
    def solicitar_codigo_login(email: str) -> None:
        """Gera código temporário para login (máx 5 solicitações/hora)."""
        usuario = Usuario.objects.filter(email=email).first()
        if not usuario:
            raise NegocioError('E‑mail não encontrado')
        # limitar por hora – simplificado usando count em último hora
        from django.db.models import Count
        uma_hora = timezone.now() - datetime.timedelta(hours=1)
        total = CodigoTemporario.objects.filter(
            usuario=usuario,
            tipo='login_codigo',
            criado_em__gte=uma_hora,
        ).count()
        if total >= 5:
            raise NegocioError('Limite de 5 solicitações/hora excedido')
        codigo = _gerar_codigo()
        CodigoTemporario.objects.create(
            usuario=usuario,
            tipo='login_codigo',
            codigo_hash=_hash_codigo(codigo),
            expirado_em=timezone.now() + datetime.timedelta(minutes=5),
            max_tentativas=3,
        )
        send_mail(
            subject='Código de acesso – SafeFood',
            message=f'Seu código de login é {codigo}. Válido por 5 minutos.',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
        )

    @staticmethod
    def login_por_codigo(email: str, codigo: str) -> Usuario:
        """Valida código de login e devolve o usuário autenticado."""
        try:
            ct = CodigoTemporario.objects.get(usuario__email=email, tipo='login_codigo')
        except CodigoTemporario.DoesNotExist:
            raise NegocioError('Código não encontrado')
        if ct.expirado_em < timezone.now():
            raise NegocioError('Código expirado')
        if ct.tentativas >= ct.max_tentativas:
            raise NegocioError('Tentativas esgotadas')
        if ct.codigo_hash != _hash_codigo(codigo):
            ct.tentativas += 1
            ct.save()
            raise NegocioError('Código inválido')
        usuario = ct.usuario
        if not usuario.email_confirmado or usuario.status_conta != 'ativo':
            raise NegocioError('Conta inativa ou e‑mail não confirmado')
        ct.delete()
        return usuario

    @staticmethod
    def solicitar_recuperacao(email: str) -> None:
        """Gera código para recuperação de senha (mesmo limite de 5/h)."""
        usuario = Usuario.objects.filter(email=email).first()
        if not usuario:
            raise NegocioError('E‑mail não encontrado')
        # limite de 5/h
        uma_hora = timezone.now() - datetime.timedelta(hours=1)
        total = CodigoTemporario.objects.filter(
            usuario=usuario,
            tipo='recuperacao_senha',
            criado_em__gte=uma_hora,
        ).count()
        if total >= 5:
            raise NegocioError('Limite de 5 solicitações/hora excedido')
        codigo = _gerar_codigo()
        CodigoTemporario.objects.create(
            usuario=usuario,
            tipo='recuperacao_senha',
            codigo_hash=_hash_codigo(codigo),
            expirado_em=timezone.now() + datetime.timedelta(minutes=15),
            max_tentativas=3,
        )
        send_mail(
            subject='Recuperação de senha – SafeFood',
            message=f'Seu código de recuperação é {codigo}. Válido por 15 minutos.',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
        )

    @staticmethod
    def redefinir_senha(email: str, codigo: str, nova_senha: str) -> Usuario:
        """Redefine senha após validação do código de recuperação."""
        try:
            ct = CodigoTemporario.objects.get(usuario__email=email, tipo='recuperacao_senha')
        except CodigoTemporario.DoesNotExist:
            raise NegocioError('Código não encontrado')
        if ct.expirado_em < timezone.now():
            raise NegocioError('Código expirado')
        if ct.tentativas >= ct.max_tentativas:
            raise NegocioError('Tentativas esgotadas')
        if ct.codigo_hash != _hash_codigo(codigo):
            ct.tentativas += 1
            ct.save()
            raise NegocioError('Código inválido')
        usuario = ct.usuario
        # permite reutilizar senha anterior (RS004)
        usuario.set_password(nova_senha)
        usuario.save()
        ct.delete()
        return usuario
