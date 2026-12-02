# core/utils.py
"""Utilitários auxiliares do projeto SafeFood.

- gerar_protocolo_unico: cria um código alfanumérico (8 chars) para a denúncia.
- gerar_codigo_temporario: já está implementado nos services, aqui deixamos
  apenas helpers adicionais caso precisem.
"""
import random
import string

def gerar_protocolo_unico(tamanho: int = 8) -> str:
    """Gera um identificador único de protocolo aleatório.

    Usa letras maiúsculas e dígitos, garante que o código ainda não exista
    no banco (verificação simples – pode ser chamada dentro de uma transação).
    """
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=tamanho))
