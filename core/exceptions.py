# core/exceptions.py
"""Exceções de domínio para o SafeFood.

Todas as regras de negócio levantam ``NegocioError`` que as views
capturam e convertem em respostas HTTP adequadas (400/403 etc.).
"""

class NegocioError(Exception):
    """Exceção genérica para violação de regra de negócio.

    A mensagem deve ser amigável para o usuário final.
    """
    pass
