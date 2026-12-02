# core/models.py

"""Modelos de domínio do SafeFood.

Seguindo a arquitetura MVT com camada Service, os models contêm apenas
campos e relacionamentos, sem lógica de negócio. As regras de negócio
ficam nos services (core/services/*).
"""

import uuid
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager

# ---------------------------------------------------------------------------
# Usuário customizado (conforme ADR 0002)
# ---------------------------------------------------------------------------
class UsuarioManager(BaseUserManager):
    def _create_user(self, email, senha, **extra_fields):
        if not email:
            raise ValueError('Email obrigatório')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(senha)
        user.save(using=self._db)
        return user

    def create_user(self, email, senha=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, senha, **extra_fields)

    def create_superuser(self, email, senha, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        return self._create_user(email, senha, **extra_fields)


class Usuario(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nome_completo = models.CharField('Nome completo', max_length=150)
    cpf = models.CharField('CPF', max_length=14, unique=True)
    email = models.EmailField('E‑mail', unique=True)
    perfil = models.CharField(
        max_length=20,
        choices=[
            ('usuario_comum', 'Usuário comum'),
            ('agente', 'Agente da Vigilância'),
            ('administrador', 'Administrador'),
        ],
    )
    status_conta = models.CharField(
        max_length=20,
        choices=[('pendente', 'Pendente'), ('ativo', 'Ativo'), ('inativo', 'Inativo')],
        default='pendente',
    )
    email_confirmado = models.BooleanField(default=False)
    data_cadastro = models.DateTimeField(auto_now_add=True)

    # campos requeridos pelo admin
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    objects = UsuarioManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['nome_completo', 'cpf']

    class Meta:
        db_table = 'usuario'

    def __str__(self):
        return f"{self.nome_completo} ({self.email})"

# ---------------------------------------------------------------------------
# Denúncia
# ---------------------------------------------------------------------------
class Denuncia(models.Model):
    STATUS_CHOICES = [
        ('aguardando_fiscalizacao', 'Aguardando Fiscalização'),
        ('cancelada', 'Cancelada'),
        ('reativada', 'Reativada'),
        ('reativacao_recusada', 'Reativação recusada'),
        ('em_fiscalizacao', 'Em Fiscalização'),
        ('fiscalizacao_concluida', 'Fiscalização concluída'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    protocolo = models.CharField('Protocolo', max_length=20, unique=True)
    nome_estabelecimento = models.CharField('Estabelecimento', max_length=150)
    endereco = models.CharField('Endereço', max_length=255)
    descricao = models.TextField('Descrição', max_length=1000)
    data_ocorrencia = models.DateField('Data da ocorrência')
    data_registro = models.DateTimeField('Data de registro', auto_now_add=True, db_index=True)
    status = models.CharField('Situação', max_length=30, choices=STATUS_CHOICES, default='aguardando_fiscalizacao')
    qtd_reavaliacoes = models.PositiveSmallIntegerField(default=0)
    denunciante = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='denuncias')
    agente_responsavel = models.ForeignKey(
        Usuario,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='denuncias_assumidas',
    )
    justificativa_cancelamento = models.TextField(null=True, blank=True, max_length=500)
    justificativa_reativacao = models.TextField(null=True, blank=True, max_length=500)
    justificativa_reversao = models.TextField(null=True, blank=True, max_length=500)

    class Meta:
        db_table = 'denuncia'
        constraints = [
            models.CheckConstraint(
                check=models.Q(qtd_reavaliacoes__gte=0, qtd_reavaliacoes__lte=3),
                name='qtd_reavaliacoes_entre_0_e_3',
            )
        ]

    def __str__(self):
        return f"{self.protocolo} - {self.nome_estabelecimento}"

# ---------------------------------------------------------------------------
# Anexo
# ---------------------------------------------------------------------------
class Anexo(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    denuncia = models.ForeignKey(Denuncia, on_delete=models.CASCADE, related_name='anexos')
    arquivo = models.BinaryField()
    nome_arquivo = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100)
    visivel_publico = models.BooleanField(default=True)

    class Meta:
        db_table = 'anexo'

# ---------------------------------------------------------------------------
# Código temporário (e‑mail, login, recuperação)
# ---------------------------------------------------------------------------
class CodigoTemporario(models.Model):
    TIPO_CHOICES = [
        ('confirmacao_email', 'Confirmação de e‑mail'),
        ('login_codigo', 'Login por código'),
        ('recuperacao_senha', 'Recuperação de senha'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='codigos_temporarios')
    tipo = models.CharField('Tipo', max_length=20, choices=TIPO_CHOICES)
    codigo_hash = models.CharField('Hash do código', max_length=255)  # armazenado como hash SHA‑256
    expirado_em = models.DateTimeField('Expira em')
    tentativas = models.PositiveSmallIntegerField(default=0)
    max_tentativas = models.PositiveSmallIntegerField(default=3)

    class Meta:
        db_table = 'codigo_temporario'
        indexes = [models.Index(fields=['codigo_hash', 'tipo'])]

# ---------------------------------------------------------------------------
# Atendimento da fiscalização
# ---------------------------------------------------------------------------
class Atendimento(models.Model):
    RESULTADO_CHOICES = [
        ('inconclusiva', 'Inconclusiva'),
        ('nenhuma_irregularidade', 'Nenhuma irregularidade'),
        ('irregularidade', 'Irregularidade'),
        ('solucionada', 'Solucionada'),
    ]
    MEDIDAS_CHOICES = [
        ('nenhuma', 'Nenhuma'),
        ('advertencia', 'Advertência'),
        ('interdicao', 'Interdição'),
        ('fechamento', 'Fechamento'),
        ('multa', 'Multa'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    denuncia = models.OneToOneField(Denuncia, on_delete=models.CASCADE, related_name='atendimento')
    agente = models.ForeignKey(Usuario, on_delete=models.PROTECT, limit_choices_to={'perfil': 'agente'})
    resultado = models.CharField(max_length=30, choices=RESULTADO_CHOICES)
    descricao = models.TextField(max_length=5000)
    medidas = models.JSONField()  # lista de strings (enum MEDIDAS_CHOICES)
    data_conclusao = models.DateTimeField(auto_now_add=True)
    bloqueado = models.BooleanField(default=False)

    class Meta:
        db_table = 'atendimento'

# ---------------------------------------------------------------------------
# Auditoria (apenas inserções)
# ---------------------------------------------------------------------------
class Auditoria(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tabela = models.CharField(max_length=50)
    registro_id = models.UUIDField(null=True, blank=True)
    acao = models.CharField(max_length=20)  # INSERT, UPDATE, DELETE
    usuario = models.ForeignKey(Usuario, null=True, on_delete=models.SET_NULL)
    timestamp = models.DateTimeField(auto_now_add=True)
    detalhes = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = 'auditoria'
        # Imutabilidade garantida por triggers no banco (não via Django)

# ---------------------------------------------------------------------------
# Transferência de fiscalização (pendente)
# ---------------------------------------------------------------------------
class Transferencia(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    denuncia = models.OneToOneField(Denuncia, on_delete=models.CASCADE, related_name='transferencia')
    agente_origem = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name='transferencias_enviadas')
    agente_destino = models.ForeignKey(Usuario, on_delete=models.PROTECT, related_name='transferencias_recebidas')
    motivo = models.CharField(max_length=500)
    status = models.CharField(
        max_length=20,
        choices=[('pendente', 'Pendente'), ('aceita', 'Aceita'), ('recusada', 'Recusada')],
        default='pendente',
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'transferencia'

# ---------------------------------------------------------------------------
# Notificação interna (app)
# ---------------------------------------------------------------------------
class Notificacao(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE, related_name='notificacoes')
    titulo = models.CharField(max_length=255)
    mensagem = models.TextField()
    lida = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'notificacao'
        ordering = ['-criado_em']
