# Spec 0003: Denúncias e Anexos

- **Status:** Proposto
- **Requisitos:** RF-003, RF-003.1, RF-003.2, RF-003.3, RF-003.4, RF-003.5, RNF-05, RS-005, RS-009
- **Decisões:** [ADR 0102 – Validação de anexos e armazenamento seguro](../adr/0102-valida-anexos.md)
- **Depende de:** Spec 0002 (Cadastro e Autenticação)

## Modelo `Denuncia`
| Campo | Tipo | Restrições |
|---|---|---|
| id | UUID (PK) | auto_generated |
| protocolo | varchar(20) | unique, not null |
| nome_estabelecimento | varchar(150) | not null |
| endereco | varchar(255) | not null |
| descricao | text | not null, max 1000 chars |
| data_ocorrencia | date | must be <= today (trigger) |
| data_registro | timestamp with tz | default now(), index |
| status | enum(`aguardando_fiscalizacao`, `cancelada`, `reativada`, `reativacao_recusada`, `em_fiscalizacao`, `fiscalizacao_concluida`) | not null, default `aguardando_fiscalizacao` |
| qtd_reavaliacoes | integer | default 0, CHECK (qtd_reavaliacoes BETWEEN 0 AND 3) |
| denunciante_id | FK → Usuario(id) | not null |
| agente_responsavel_id | FK → Usuario(id) | nullable |
| justificativa_cancelamento | text | nullable, max 500 chars |
| justificativa_reativacao | text | nullable, max 500 chars |
| justificativa_reversao | text | nullable, max 500 chars |

## Modelo `Anexo`
| Campo | Tipo | Restrições |
|---|---|---|
| id | UUID (PK) | auto_generated |
| denuncia_id | FK → Denuncia(id) | not null, on delete cascade |
| arquivo | bytea | max 50 MB |
| nome_arquivo | varchar(255) | not null |
| mime_type | varchar(100) | not null |
| visivel_publico | boolean | default true |

## Services
- `DenunciaService.criar(dados_denuncia, lista_anexos, denunciante)`
  - Gera `protocolo` (hash único), cria registro `Denuncia` com status `aguardando_fiscalizacao`.
  - Valida cada anexo via `AnexoValidator` (tipo MIME permitido, tamanho ≤ 50 MB, assinatura de arquivo). Armazena em `bytea` ou storage externo (s3‑like) e registra `visivel_publico=true`.
- `DenunciaService.editar(id, dados, anexos_novos, anexos_removidos, usuario)`
  - Permite edição somente se `status` está em `aguardando_fiscalizacao`.
  - Se houver agente já atribuído, cria notificação ao agente.
  - Atualiza anexos adicionando ou removendo, respeitando limites (máx 5 anexos).
- `DenunciaService.cancelar(id, justificativa, denunciante)`
  - Verifica `status == aguardando_fiscalizacao`.
  - Atualiza `status` para `cancelada`, salva `justificativa_cancelamento`.
  - Marca todos `Anexo.visivel_publico = false`.
  - Notifica agente (se houver) e registra auditoria.
- `DenunciaService.reativar(id, justificativa, denunciante)`
  - Verifica `status == cancelada`.
  - Incrementa `qtd_reavaliacoes`; impede se já > 3.
  - Atualiza `status` para `reativada` e salva `justificativa_reativacao`.
  - `Anexo.visivel_publico` volta a `true`.
- `DenunciaService.aprovar_reativacao(id, admin)`
  - Muda `status` para `aguardando_fiscalizacao` sem consumir a cota do denunciante.
- `DenunciaService.recusar_reativacao(id, justificativa, admin)`
  - Muda `status` para `reativacao_recusada`, salva justificativa.
- `DenunciaService.listar_filtros(filtros, pagina, tamanho=10)`
  - Suporta busca por `nome_estabelecimento` (contém), `status`, `data_registro` intervalo.
  - Ordena `data_registro DESC`.
  - Retorna paginator de objetos `Denuncia`.

## Rotas (`app_name = "denuncias"`)
| Método | URL | View | Acesso |
|---|---|---|---|
| POST | `/api/denuncias/` | `DenunciaCreateView` | `usuario_comum` |
| PATCH | `/api/denuncias/<uuid:id>/` | `DenunciaUpdateView` | Dono (ou agente se `status` ainda permite) |
| POST | `/api/denuncias/<uuid:id>/cancelar/` | `DenunciaCancelView` | Dono |
| POST | `/api/denuncias/<uuid:id>/reativar/` | `DenunciaReativarView` | Dono |
| POST | `/api/denuncias/<uuid:id>/aprovar-reativacao/` | `DenunciaAprovarReativacaoView` | Administrador |
| POST | `/api/denuncias/<uuid:id>/recusar-reativacao/` | `DenunciaRecusarReativacaoView` | Administrador |
| GET | `/api/denuncias/` | `DenunciaListView` | Público (sem login) |
| GET | `/api/denuncias/<uuid:id>/` | `DenunciaDetailView` | Público |

## Testes
- [ ] Criação aceita até 5 anexos, cada um ≤ 50 MB e tipo permitido.
- [ ] Edição bloqueada após `em_fiscalizacao`.
- [ ] Cancelamento gera `status cancelada`, oculta anexos e notifica agente.
- [ ] Reativação incrementa `qtd_reavaliacoes` e respeita limite 3.
- [ ] Aprovação de reativação pelo admin não consome quota do denunciante.
- [ ] Listagem filtra corretamente por nome, status e datas.

## Comentários
- A validação de tipos MIME e assinatura de arquivos é feita em `AnexoValidator` (padrão da disciplina). Em produção, armazenar arquivos em bucket S3 com ACL restrita; aqui usamos `bytea` por simplicidade.
- A camada de service garante que nenhuma regra de negócio seja espalhada nas views ou nos models.
