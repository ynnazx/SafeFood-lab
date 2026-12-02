# Spec 0002: Cadastro e Autenticação

- **Status:** Proposto
- **Requisitos:** RF-001, RF-002, RNF-01, RNF-02, RNF-03, RNF-04, RNF-06, RS-001, RS-002, RS-003, RS-004, RS-012
- **Decisões:** [ADR 0100 – Uso de Argon2id para hashing de senhas](../adr/0100-uso-argon2id.md), [ADR 0101 – Código temporário de verificação via e‑mail](../adr/0101-codigos-temporarios.md)
- **Depende de:** *nenhum*

## Modelo `Usuario`
| Campo | Tipo | Restrições |
|---|---|---|
| id | UUID (PK) | auto_generated |
| nome_completo | varchar(150) | not null |
| cpf | varchar(14) | unique, not null, regex `\d{3}\.\d{3}\.\d{3}\-\d{2}` |
| email | varchar(254) | unique, not null |
| senha_hash | varchar(255) | not null (Argon2id) |
| perfil | enum(`usuario_comum`, `agente`, `administrador`) | not null |
| status_conta | enum(`pendente`, `ativo`, `inativo`) | not null, default `pendente` |
| email_confirmado | boolean | default false |
| data_cadastro | timestamp with time zone | default now() |

## Modelo `CodigoTemporario`
(uso para confirmação de e‑mail, login por código e recuperação de senha – veja ADR 0101)
| Campo | Tipo | Restrições |
|---|---|---|
| id | UUID (PK) |
| usuario_id | FK → Usuario(id) |
| tipo | enum(`confirmacao_email`, `login_codigo`, `recuperacao_senha`) |
| codigo | varchar(6) | not null |
| expirado_em | timestamp with tz |
| tentativas | integer | default 0 |
| max_tentativas | integer | default 3 |

## Services
- `AuthService.cadastrar(nome, cpf, email, senha, perfil, codigo_autorizacao?)`
  - Cria usuário pendente, gera `CodigoTemporario` de confirmação (6 dígitos, 5 min).
  - Se `perfil` é `agente` ou `administrador` e `codigo_autorizacao` válido, o status passa para `ativo` após confirmação de e‑mail.
- `AuthService.confirmar_email(codigo)`
  - Valida código, marca `email_confirmado=true` e, se houver `codigo_autorizacao` válido, define `status_conta='ativo'`.
- `AuthService.login(email, senha)`
  - Verifica senha via Argon2id, status `ativo` e `email_confirmado`.
- `AuthService.solicitar_codigo_login(email)`
  - Gera `CodigoTemporario` (`login_codigo`) com limite de 5 solicitações/hora por e‑mail.
- `AuthService.login_por_codigo(email, codigo)`
  - Valida código (5 min, 3 tentativas) e cria sessão.
- `AuthService.solicitar_recuperacao(email)`
  - Gera `CodigoTemporario` (`recuperacao_senha`) com limite de 5/hora.
- `AuthService.redefinir_senha(email, codigo, nova_senha)`
  - Valida código, permite reutilizar senha anterior.

## Rotas (`app_name = "auth"`)
| Método | URL | View | Acesso |
|---|---|---|---|
| POST | `/api/auth/cadastro/` | `CadastroView` | Público |
| POST | `/api/auth/confirmar-email/` | `ConfirmarEmailView` | Público |
| POST | `/api/auth/login/` | `LoginView` | Público |
| POST | `/api/auth/login-codigo/` | `LoginCodigoView` | Público |
| POST | `/api/auth/recuperar-senha/` | `RecuperarSenhaView` | Público |
| POST | `/api/auth/redefinir-senha/` | `RedefinirSenhaView` | Público |

## Testes
- [ ] Cadastro cria usuário pendente e envia código.
- [ ] Confirmação de e‑mail ativa conta quando código de autorização válido.
- [ ] Limite de 5 solicitações/hora é imposto.
- [ ] Login falha após 5 tentativas de senha (RS004).
- [ ] Recuperação de senha funciona com código válido e respeita limite.

## Comentários
- Todas as regras de negócio estão no `AuthService`; as views apenas delegam e tratam exceções.
- Os códigos temporários são armazenados criptografados (hash SHA‑256) e expirados automaticamente.
