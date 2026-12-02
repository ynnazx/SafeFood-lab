# core/services/denuncia_service.py
"""Serviços de gerenciamento de denúncias e anexos.

Implementa as regras descritas na Spec 0003 (Denúncias e Anexos) e
na Spec 0004 (Cancelamento e Reativação). Todas as regras de negócio
estão aqui; as views apenas chamam os métodos e tratam ``NegocioError``.
"""

import uuid
from django.utils import timezone
from django.db import transaction
from django.core.exceptions import ObjectDoesNotExist
from ..models import Denuncia, Anexo, Usuario, Auditoria
from ..exceptions import NegocioError
from ..utils import gerar_protocolo_unico

# ---------------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------------
def _criar_auditoria(usuario: Usuario, tabela: str, registro_id: uuid.UUID, acao: str, detalhes: dict | None = None):
    Auditoria.objects.create(
        usuario=usuario,
        tabela=tabela,
        registro_id=registro_id,
        acao=acao,
        detalhes=detalhes or {},
    )

# ---------------------------------------------------------------------------
# Service principal
# ---------------------------------------------------------------------------
class DenunciaService:
    @staticmethod
    @transaction.atomic
    def criar(dados: dict, anexos: list[dict], denunciante: Usuario) -> Denuncia:
        """Cria uma denúncia em ``aguardando_fiscalizacao``.

        * ``dados`` contém os campos da denúncia conforme o modelo.
        * ``anexos`` é uma lista de dicts {'arquivo': bytes, 'nome': str, 'mime': str}.
        """
        protocolo = gerar_protocolo_unico()
        denuncia = Denuncia.objects.create(
            protocolo=protocolo,
            nome_estabelecimento=dados['nome_estabelecimento'],
            endereco=dados['endereco'],
            descricao=dados['descricao'],
            data_ocorrencia=dados['data_ocorrencia'],
            denunciante=denunciante,
            status='aguardando_fiscalizacao',
        )
        # Anexos
        for a in anexos:
            if a['tamanho'] > 50 * 1024 * 1024:
                raise NegocioError('Anexo maior que 50 MB')
            Anexo.objects.create(
                denuncia=denuncia,
                arquivo=a['arquivo'],
                nome_arquivo=a['nome'],
                mime_type=a['mime'],
                visivel_publico=True,
            )
        _criar_auditoria(denunciante, 'denuncia', denuncia.id, 'INSERT', {'protocolo': protocolo})
        return denuncia

    @staticmethod
    @transaction.atomic
    def editar(denuncia_id: uuid.UUID, dados: dict, anexos_novos: list[dict], anexos_remover_ids: list[uuid.UUID], usuario: Usuario) -> Denuncia:
        """Edita denúncia enquanto ainda está em ``aguardando_fiscalizacao``.

        Apenas o denunciante pode editar; se houver agente atribuído, uma
        notificação será disparada (não implementada aqui, mas registrada
        na auditoria).
        """
        try:
            denuncia = Denuncia.objects.select_for_update().get(id=denuncia_id)
        except Denuncia.DoesNotExist:
            raise NegocioError('Denúncia não encontrada')
        if denuncia.status != 'aguardando_fiscalizacao':
            raise NegocioError('Denúncia não pode ser editada neste estado')
        if denuncia.denunciante != usuario:
            raise NegocioError('Apenas o denunciante pode editar a denúncia')
        # Atualiza campos permitidos
        for campo in ['nome_estabelecimento', 'endereco', 'descricao', 'data_ocorrencia']:
            if campo in dados:
                setattr(denuncia, campo, dados[campo])
        denuncia.save()
        # Remoção de anexos
        if anexos_remover_ids:
            Anexo.objects.filter(id__in=anexos_remover_ids, denuncia=denuncia).delete()
        # Adição de novos anexos (máx 5 total)
        total_atual = denuncia.anexos.count()
        if total_atual + len(anexos_novos) > 5:
            raise NegocioError('Excede o limite de 5 anexos por denúncia')
        for a in anexos_novos:
            if a['tamanho'] > 50 * 1024 * 1024:
                raise NegocioError('Anexo maior que 50 MB')
            Anexo.objects.create(
                denuncia=denuncia,
                arquivo=a['arquivo'],
                nome_arquivo=a['nome'],
                mime_type=a['mime'],
                visivel_publico=True,
            )
        _criar_auditoria(usuario, 'denuncia', denuncia.id, 'UPDATE', {'campos_editados': list(dados.keys())})
        return denuncia

    @staticmethod
    @transaction.atomic
    def cancelar(denuncia_id: uuid.UUID, justificativa: str, denunciante: Usuario) -> Denuncia:
        """Cancela a denúncia *antes* do início da fiscalização.
        Oculta anexos do público.
        """
        try:
            denuncia = Denuncia.objects.select_for_update().get(id=denuncia_id)
        except Denuncia.DoesNotExist:
            raise NegocioError('Denúncia não encontrada')
        if denuncia.denunciante != denunciante:
            raise NegocioError('Apenas o denunciante pode cancelar')
        if denuncia.status != 'aguardando_fiscalizacao':
            raise NegocioError('Cancelamento só permitido antes do início da fiscalização')
        denuncia.status = 'cancelada'
        denuncia.justificativa_cancelamento = justificativa[:500]
        denuncia.save()
        # Oculta anexos
        denuncia.anexos.update(visivel_publico=False)
        _criar_auditoria(denunciante, 'denuncia', denuncia.id, 'UPDATE', {'status': 'cancelada'})
        return denuncia

    @staticmethod
    @transaction.atomic
    def reativar(denuncia_id: uuid.UUID, justificativa: str, denunciante: Usuario) -> Denuncia:
        """Solicita reativação de denúncia cancelada.
        Incrementa ``qtd_reavaliacoes`` (máx 3). Não consome cota se
        aprovado por admin (fluxo ``aprovar_reativacao``).
        """
        try:
            denuncia = Denuncia.objects.select_for_update().get(id=denuncia_id)
        except Denuncia.DoesNotExist:
            raise NegocioError('Denúncia não encontrada')
        if denuncia.denunciante != denunciante:
            raise NegocioError('Apenas o denunciante pode reativar')
        if denuncia.status != 'cancelada':
            raise NegocioError('Só é possível reativar denúncias canceladas')
        if denuncia.qtd_reavaliacoes >= 3:
            raise NegocioError('Limite máximo de reativações atingido')
        denuncia.qtd_reavaliacoes += 1
        denuncia.status = 'reativada'
        denuncia.justificativa_reativacao = justificativa[:500]
        denuncia.save()
        # Torna anexos públicos novamente
        denuncia.anexos.update(visivel_publico=True)
        _criar_auditoria(denunciante, 'denuncia', denuncia.id, 'UPDATE', {'status': 'reativada'})
        return denuncia

    @staticmethod
    @transaction.atomic
    def aprovar_reativacao(denuncia_id: uuid.UUID, admin: Usuario) -> Denuncia:
        """Admin aceita reativação – volta para ``aguardando_fiscalizacao``
        sem consumir a quota do denunciante.
        """
        if admin.perfil != 'administrador':
            raise NegocioError('Acesso negado')
        denuncia = Denuncia.objects.select_for_update().get(id=denuncia_id)
        if denuncia.status != 'reativada':
            raise NegocioError('Denúncia não está em estado de reativação')
        denuncia.status = 'aguardando_fiscalizacao'
        denuncia.agente_responsavel = None  # libera agente, se houver
        denuncia.save()
        _criar_auditoria(admin, 'denuncia', denuncia.id, 'UPDATE', {'status': 'aguardando_fiscalizacao'})
        return denuncia

    @staticmethod
    @transaction.atomic
    def recusar_reativacao(denuncia_id: uuid.UUID, justificativa: str, admin: Usuario) -> Denuncia:
        """Admin recusa reativação, mantendo ``reativacao_recusada``.
        A quota ainda foi consumida (já incrementada em ``reativar``).
        """
        if admin.perfil != 'administrador':
            raise NegocioError('Acesso negado')
        denuncia = Denuncia.objects.select_for_update().get(id=denuncia_id)
        if denuncia.status != 'reativada':
            raise NegocioError('Denúncia não está em estado de reativação')
        denuncia.status = 'reativacao_recusada'
        denuncia.justificativa_reativacao = justificativa[:500]
        denuncia.save()
        _criar_auditoria(admin, 'denuncia', denuncia.id, 'UPDATE', {'status': 'reativacao_recusada'})
        return denuncia

    @staticmethod
    def listar_filtros(filtros: dict, pagina: int = 1, tamanho: int = 10):
        """Retorna queryset paginado conforme filtros:
        - ``nome_estabelecimento`` (contém, case‑insensitive)
        - ``status`` (lista de statuses)
        - ``data_inicio`` / ``data_fim`` (intervalo de ``data_registro``)
        """
        qs = Denuncia.objects.all()
        if nome := filtros.get('nome'):
            qs = qs.filter(nome_estabelecimento__icontains=nome)
        if status_list := filtros.get('status'):
            qs = qs.filter(status__in=status_list)
        if di := filtros.get('data_inicio'):
            qs = qs.filter(data_registro__gte=di)
        if df := filtros.get('data_fim'):
            qs = qs.filter(data_registro__lte=df)
        qs = qs.order_by('-data_registro')
        offset = (pagina - 1) * tamanho
        return qs[offset:offset + tamanho]
