# Spec 0001: Fundação e Banco de Dados

- **Status:** Proposto
- **Requisitos:** RF-001 a RF-010 (infraestrutura geral), RNF-04, RNF-09, RS009, RS013
- **Decisões:** [ADR 0001 – MVT com camada de service](../adr/0001-mvt-com-camada-de-service.md)
- **Depende de:** *nenhum*

## Modelo `Usuario`
| Campo | Tipo | Restrições |
|---|---|---|
| id | UUID (PK) | auto\_generated |
| nome_completo | varchar(150) | not null |
| cpf | varchar(14) | unique, not null, regex `\d{3}\.\d{3}\.\d{3}\-\d{2}` |
| email | varchar(254) | unique, not null |
| senha_hash | varchar(255) | not null (Argon2id) |
| perfil | enum(`usuario_comum`, `agente`, `administrador`) | not null |
| status_conta | enum(`pendente`, `ativo`, `inativo`) | not null, default `pendente` |
| email_confirmado | boolean | default false |
| data_cadastro | timestamp with time zone | default now() |

## Modelo `Denuncia`
| Campo | Tipo | Restrições |
|---|---|---|
| id | UUID (PK) | auto\_generated |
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

## Modelo `Anexo`
| Campo | Tipo | Restrições |
|---|---|---|
| id | UUID (PK) | auto\_generated |
| denuncia_id | FK → Denuncia(id) | not null, on delete cascade |
| arquivo | bytea | max 50 MB |
| nome_arquivo | varchar(255) | not null |
| mime_type | varchar(100) | not null |
| visivel_publico | boolean | default true |

## Modelo `Atendimento`
| Campo | Tipo | Restrições |
|---|---|---|
| id | UUID (PK) | auto\_generated |
| denuncia_id | FK → Denuncia(id) | unique, not null |
| agente_id | FK → Usuario(id) | not null |
| resultado | enum(`inconclusiva`, `nenhuma_irregularidade`, `irregularidade`, `solucionada`) | not null |
| descricao | text | max 5000 chars |
| medidas | jsonb (array of enum) | not null |
| data_conclusao | timestamp with tz | not null |
| bloqueado | boolean | default false |

## Modelo `CodigoTemporario`
| Campo | Tipo | Restrições |
|---|---|---|
| id | UUID (PK) |
| usuario_id | FK → Usuario(id) |
| tipo | enum(`confirmacao_email`, `login_codigo`, `recuperacao_senha`) |
| codigo | varchar(6) | not null |
| expirado_em | timestamp with tz |
| tentativas | integer | default 0 |
| max_tentativas | integer | default 3 |

## Modelo `Auditoria`
| Campo | Tipo | Restrições |
|---|---|---|
| id | UUID (PK) |
| tabela | varchar(50) |
| registro_id | uuid |
| acao | varchar(20) |
| usuario_id | FK → Usuario(id) |
| timestamp | timestamp with tz |
| detalhes | jsonb |

## Triggers & Constraints
- **Trigger `check_data_ocorrencia`**: impede inserções/updates de `Denuncia.data_ocorrencia` futura.
- **Trigger `auditoria_insert`**: grava inserções/updates/deletes nas tabelas sensíveis (Usuario, Denuncia, Atendimento).
- **Indice `idx_denuncia_data_registro`** em `Denuncia(data_registro)` para facilitar paginação.

## Services
- `AuthService` – trata criação de usuários, códigos temporários, login, recuperação.
- `DenunciaService` – cria/edita denúncias, validações de anexos, transição de estado, cancela, reativa, conta reavaliações.
- `FiscalizacaoService` – assunção, início, reversão, transferência, contagem de simultâneos.
- `AtendimentoService` – rascunho, validação de resultado/medidas, conclusão, bloqueio.
- `RelatorioService` – geração de PDF via ReportLab a partir de consultas filtradas.
- `AdminService` – códigos de autorização, aprovação/recusa de contas, exclusão lógica, auditoria.

## Rotas (`app_name = "core"`)
| Método | URL | View | Acesso |
|---|---|---|---|
| POST | `/api/auth/cadastro/` | `CadastroView` | Público |
| POST | `/api/auth/login/` | `LoginView` | Público |
| POST | `/api/denuncias/` | `DenunciaCreateView` | `usuario_comum` |
| PATCH | `/api/denuncias/<uuid:id>/` | `DenunciaUpdateView` | Dono ou agente (dependendo do estado) |
| POST | `/api/denuncias/<uuid:id>/cancelar/` | `DenunciaCancelView` | Dono |
| POST | `/api/denuncias/<uuid:id>/reativar/` | `DenunciaReativarView` | Dono |
| POST | `/api/fiscalizacao/<uuid:id>/assumir/` | `FiscalizarAssumirView` | Agente |
| POST | `/api/fiscalizacao/<uuid:id>/iniciar/` | `FiscalizarIniciarView` | Agente |
| POST | `/api/fiscalizacao/<uuid:id>/reverter/` | `FiscalizarReverterView` | Agente |
| POST | `/api/fiscalizacao/<uuid:id>/transferir/` | `FiscalizarTransferirView` | Agente |
| POST | `/api/atendimento/<uuid:id>/concluir/` | `AtendimentoConcluirView` | Agente |
| GET | `/api/relatorios/` | `RelatorioListView` | Público |
| GET | `/api/relatorios/<uuid:id>/pdf/` | `RelatorioPDFView` | Público |

## Testes
- Cada service tem testes unitários cobrindo caminhos felizes e de erro.
- Views têm testes de integração usando `APIClient` para garantir permissões, retornos corretos e fluxo de estado.
- Testes de trigger (`check_data_ocorrencia`) garantem erro ao inserir data futura.
- Testes de auditoria confirmam que `Auditoria` possui apenas inserções.

## Comentários
- Todas as regras de negócio permanecem em services, seguindo a política de MVT.
- Os modelos são “fat‑free”, contendo apenas campos e relacionamentos.
- As migrations gerarão os triggers e papéis PostgreSQL descritos.
