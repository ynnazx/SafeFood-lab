# Estado atual

Atualizado em: 2026-11-26

Este arquivo guarda apenas o que não está em outro lugar. Mantenha-o com cerca de 30 linhas e retire o que estiver resolvido.

## Em andamento

- Etapa 1 (PRD) concluída e aguardando revisão/aprovação (`Status: Proposto` em `docs/prd/0001-safefood.md`).

## Próximos passos

1. Etapa 2: Criar `docs/arquitetura.md`, `docs/adr/` e `docs/specs/0001` a `0009`.
2. Etapa 3: Implementar o projeto Django + PostgreSQL seguindo MVT, CBVs (`django.views.View`) e services.
3. Etapa 4: Executar migrations, trigger, índice, roles, view pública e suíte de testes; consolidar entrega.

## Pendências

- Verificar disponibilidade de PostgreSQL (local ou Docker) na máquina antes da Etapa 3/4.
- Integrações externas sem credenciais (SMTP real, API da Vigilância Sanitária e antivírus dedicado) serão isoladas por adaptadores com fallback local documentado.
