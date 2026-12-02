# Arquitetura

## Visão geral

O **SafeFood** segue o padrão **MVT** (Model‑View‑Template) com **camada de Service** responsável por toda a lógica de negócio, conforme definido no [ADR 0001 – MVT com camada de service](../adr/0001-mvt-com-camada-de-service.md). Cada requisição HTTP percorre o fluxo:

```mermaid
flowchart LR
    Requisicao([Requisição HTTP]) --> URL[URL]
    URL --> View[View (classe django.views.View)]
    View --> Service[Service]
    Service --> Model[Model / ORM]
    Service --> Form[Form]
    View --> Template[Template]
    View --> Redirect[Redirect]
    Template --> Resposta([Resposta HTTP])
    Redirect --> Resposta
```

### Componentes principais

- **Models (`app/models/`)** – representação de entidades persistentes (Usuário, Denúncia, Anexo, Atendimento, CódigoTemporario, Notificacao, Auditoria, etc.).
- **Services (`app/services/`)** – regras de negócio, validações de domínio e orquestração de transações. Não recebem `request` nem retornam `HttpResponse`.
- **Views (`app/views/`)** – classes herdando de `django.views.View`, recebem o `request`, chamam o service adequado e retornam `render` ou `redirect`.
- **Forms (`app/forms/`)** – validação de entrada de dados, sem persistência direta (`form.save()` nunca é usado).
- **Templates (`app/templates/`)** – HTML sem lógica de negócio, com escapes automáticos.
- **Admin (`app/admin.py`)** – interface administrativa que delega operações a services, mantendo a camada de regras de negócio.
- **Middleware** – controle de sessão, proteção CSRF, limitação de tentativa de login e bloqueio de contas.
- **Adaptadores externos** – módulos (`app/integrations/`) que encapsulam chamadas a serviços externos (SMTP, API da Vigilância Sanitária, scanner antivírus). São simulados em desenvolvimento.
- **Banco de Dados PostgreSQL** – esquema definido por migrations; inclui:
  - Triggers que impedem `data_ocorrencia` futura.
  - Índice em `data_registro`.
  - Papéis `safefood_admin`, `safefood_user`, `safefood_auditor` com permissões granulares.
  - View pública `vw_consulta_publica` que remove dados pessoais do denunciante e do agente.
- **Arquitetura de segurança** – uso de `Argon2id` para senhas, HTTPS obrigatório, políticas de bloqueio, limites de solicitações de códigos, auditoria imutável e logs de segurança.

### Camada de Service – Responsabilidades

| Serviço | Responsabilidades chave |
|---|---|
| `AuthService` | Cadastro, verificação de e‑mail, códigos temporários, login, recuperação de senha, controle de tentativas. |
| `DenunciaService` | Criação/edição de denúncias, validação de anexos, transição de estados, cancelamento, reativação, contagem de reavaliações. |
| `FiscalizacaoService` | Assunção de denúncias, início/reversão/transferência de fiscalização, limites simultâneos, registro de atendimentos. |
| `AtendimentoService` | Criação/edição de rascunho de atendimento, validação de resultado/medidas, conclusão definitiva, notificação ao denunciante. |
| `AdminService` | Gerenciamento de códigos de autorização, aprovação/recusa de contas, exclusão lógica e restauração de registros, auditoria. |
| `RelatorioService` | Geração de PDFs (via ReportLab) com filtros, resumo estatístico, sem exposições de identidade. |
| `IntegracaoVigilanciaService` | Adaptador para consulta de licenças e envio de resultados à Vigilância Sanitária (simulado). |
| `NotificacaoService` | Criação de notificações internas (app), e‑mail e push (simulado). |

### Estratégia de implantação

- **Desenvolvimento** – ambiente virtual Python (`venv`), `docker-compose.yml` opcional para PostgreSQL.
- **Produção** – container Docker com gunicorn, PostgreSQL, HTTPS via reverse‑proxy (NGINX/Traefik). Backup diário de banco e arquivos de anexo.

---

## Referências

- [ADR 0001 – MVT com camada de service](../adr/0001-mvt-com-camada-de-service.md)
- [ADR 0002 – Modelo de usuário customizado](../adr/0002-modelo-de-usuario-customizado.md)
- [PRD 0001 – SafeFood](../prd/0001-safefood.md)
