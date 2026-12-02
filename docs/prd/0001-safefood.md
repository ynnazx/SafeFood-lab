# PRD 0001: SafeFood — Sistema de Segurança Alimentar

- **Status:** Proposto
- **Data:** 2026-11-26
- **Especificações planejadas:**
  - [0001 — Fundação e Banco de Dados](../specs/0001-fundacao-e-banco.md)
  - [0002 — Cadastro e Autenticação](../specs/0002-cadastro-e-autenticacao.md)
  - [0003 — Denúncias e Anexos](../specs/0003-denuncias-e-anexos.md)
  - [0004 — Cancelamento e Reativação](../specs/0004-cancelamento-e-reativacao.md)
  - [0005 — Histórico e Consulta Pública](../specs/0005-historico-e-consulta-publica.md)
  - [0006 — Fiscalização (Vigilância Sanitária)](../specs/0006-fiscalizacao.md)
  - [0007 — Atendimento e Conclusão](../specs/0007-atendimento.md)
  - [0008 — Relatórios Públicos em PDF](../specs/0008-relatorios-pdf.md)
  - [0009 — Administração e Auditoria](../specs/0009-administracao-e-auditoria.md)

---

## 1. Objetivo

Oferecer o **SafeFood**, um sistema web responsivo para registro, acompanhamento e fiscalização de denúncias sobre segurança alimentar em estabelecimentos. O sistema aproxima a população dos órgãos de Vigilância Sanitária, garantindo transparência pública sobre ocorrências e resultados sem expor a identidade de quem denuncia nem a do agente fiscalizador nas consultas e relatórios públicos.

---

## 2. Escopo

- **Escopo do Produto (PRD):** Sistema completo cobrindo `RF001` a `RF010`, `RNF01` a `RNF09` e `RS001` a `RS013`.
- **Escopo de Implementação e Avaliação (`AV03`):** O critério mínimo da disciplina exige 7 funcionalidades distintas ponta a ponta com persistência e regras de negócio; por decisão de projeto, serão implementados **todos os 10 módulos funcionais (`RF001`–`RF010`)**, mantendo interfaces explícitas e adaptadores locais para integrações externas sem credenciais de produção (serviço SMTP, API da Vigilância Sanitária e scanner antivírus).

---

## 3. Perfis de uso

| Perfil | Quem é | O que precisa fazer |
|---|---|---|
| **Visitante (público)** | Qualquer pessoa sem login | Consultar o histórico público de denúncias, ver detalhes públicos e gerar relatórios em PDF sem acessar dados pessoais do denunciante ou do agente. |
| **Usuário comum (denunciante)** | Cidadão cadastrado e autenticado | Cadastrar-se e confirmar e-mail; registrar, editar e anexar provas em denúncias antes do início efetivo da fiscalização; cancelar e solicitar reativação; acompanhar suas denúncias e notificações. |
| **Agente da Vigilância Sanitária** | Fiscal autorizado por código administrativo | Cadastrar-se com código de autorização; assumir até 3 denúncias simultâneas (incluindo transferências pendentes); abandonar, iniciar, reverter ou transferir fiscalizações; consultar licenças externas sob demanda; registrar e concluir atendimentos; visualizar anexos (inclusive ocultos) e histórico operacional sem ver dados pessoais do denunciante. |
| **Administrador** | Gestor do sistema (primeiro admin implantado pela equipe técnica) | Gerar e cancelar códigos de autorização; gerenciar contas (aprovação, recusa, revogação, desativação e reativação); decidir pedidos de reativação ou reativar denúncias; editar/excluir logicamente registros administrativos elegíveis (em até 24h) e restaurá-los; consultar trilha de auditoria imutável. |

---

## 4. Fluxos principais

### 4.1 Fluxo de Cadastro, Autorização e Acesso (`RF001`, `RF002`, `RF010`)
1. O usuário escolhe o perfil (`usuario_comum`, `agente` ou `administrador`), preenche nome completo, CPF, e-mail e senha (com confirmação). Para `agente` e `administrador`, informa também o código de autorização válido emitido por um administrador ativo.
2. O sistema envia um código de verificação de 6 dígitos para o e-mail (válido por 5 minutos, até 3 tentativas) e cria a conta pendente de confirmação.
3. Confirmado o e-mail (e validado o código de autorização para perfis privilegiados), a conta torna-se `ativo` e o usuário pode autenticar-se com perfil + e-mail + senha ou com código temporário de acesso (5 minutos, 3 tentativas).
4. Caso esqueça a senha, solicita código de recuperação (15 minutos, 3 tentativas) e define nova senha (permitindo reutilizar senha anterior).

### 4.2 Ciclo de Vida da Denúncia e Fiscalização (`RF003`, `RF004`, `RF007`, `RF008`)

```
[Criada] --> aguardando_fiscalizacao
                |
                +--> (Denunciante cancela antes do início) --> cancelada
                |                                                  |
                |                       (Denunciante pede reativação, até 3x)
                |                                                  v
                |                                              reativada
                |                                                /    \
                |                                  (Admin aprova)      (Admin recusa)
                |                                       |                    v
                |                                       v          reativacao_recusada
                |                           aguardando_fiscalizacao  (nova tentativa se < 3)
                |
                +--> (Agente assume / abandona antes do início; denúncia continua aguardando_fiscalizacao)
                |
                +--> (Agente inicia fiscalização) --> em_fiscalizacao
                                                          |
                                                          +--> (Agente reverte início, até 3x) --> aguardando_fiscalizacao (mantém agente)
                                                          +--> (Agente transfere / outro aceita) --> em_fiscalizacao (novo agente)
                                                          +--> (Agente conclui atendimento) --> fiscalizacao_concluida
```

1. **Registro e edição (`RF003`):** Denunciante cria denúncia em `aguardando_fiscalizacao`, com protocolo único e até 5 anexos (50 MB cada). Pode editar dados e anexos enquanto a situação for `aguardando_fiscalizacao`, mesmo que um agente já a tenha assumido (notificando o agente).
2. **Cancelamento e reativação (`RF004`):** Antes do início efetivo (`aguardando_fiscalizacao`), o denunciante pode cancelar com justificativa pública (até 500 caracteres), ocultando anexos do público e liberando eventual agente atribuído. O denunciante pode pedir reativação (status `reativada`, limite de 3 pedidos ao longo da vida da denúncia); se o administrador aprovar, volta a `aguardando_fiscalizacao` sem agente e reexibe os anexos; se recusar, vai para `reativacao_recusada` com justificativa pública. O administrador também pode reativar diretamente uma denúncia cancelada para `aguardando_fiscalizacao` sem consumir a cota do denunciante.
3. **Fiscalização e atendimento (`RF007`, `RF008`):** O agente assume (até 3 simultâneas incluindo transferências pendentes) e inicia a fiscalização (`em_fiscalizacao`), bloqueando edição e cancelamento do denunciante. Pode reverter o início até 3 vezes ou solicitar transferência a outro agente elegível. Durante `em_fiscalizacao`, elabora rascunho de atendimento (resultado, descrição e medidas administrativas) e, ao confirmar conclusão, trava definitivamente o atendimento, altera a denúncia para `fiscalizacao_concluida`, notifica o denunciante no app e envia resultados/medidas para a interface externa da Vigilância Sanitária sem dados do denunciante.

### 4.3 Consulta Pública e Relatórios (`RF005`, `RF006`, `RF009`)
- Visitantes e usuários autenticados pesquisam denúncias por nome parcial do estabelecimento, situação e período de registro (10 itens por página, mais recentes primeiro), acessam detalhes públicos e baixam relatórios em PDF com resumo estatístico e listagem detalhada sem exposição de identidades.

---

## 5. Requisitos funcionais

### Cadastro e Acesso

- **RF001 – Cadastro (Essencial):** Permitir o cadastro de usuários e a confirmação obrigatória de e-mail antes da ativação operacional da conta.
  - **RF001.1:** Exigir nome completo (até 150 caracteres), CPF válido no formato `xxx.xxx.xxx-xx` (único), e-mail único globalmente (até 254 caracteres), senha (8 a 128 caracteres) com confirmação e seleção de perfil (`usuario_comum`, `agente` ou `administrador`).
  - **RF001.2:** Exigir código de confirmação de e-mail de 6 dígitos válido por 5 minutos, com até 3 tentativas por código e possibilidade de reenvio.
  - **RF001.3:** Exigir código de autorização administrativo válido no cadastro de `agente` e `administrador`; após confirmação do e-mail e consumo do código único, a conta é ativada como `ativo`.

- **RF002 – Login (Essencial):** Autenticar usuários e permitir recuperação de acesso.
  - **RF002.1:** Exigir seleção de perfil e autenticar por e-mail + senha ou por código temporário de acesso enviado ao e-mail (validade de 5 minutos, máximo de 3 tentativas).
  - **RF002.2:** Permitir recuperação de senha por código enviado ao e-mail (validade de 15 minutos, máximo de 3 tentativas), aceitando a reutilização de senha anterior.
  - **RF002.3:** Limitar solicitações de códigos temporários/confirmação/recuperação a 5 por hora por e-mail/usuário, prevenindo bloqueio global indevido do sistema.
  - **RF002.4:** Validar credenciais, status da conta (`ativo` e e-mail confirmado) e perfil escolhido, retornando mensagens claras sem revelar dados sensíveis nem a existência de contas.

### Denúncias, Cancelamento e Consulta Pública

- **RF003 – Denúncia (Essencial):** Registrar e gerenciar denúncias de segurança alimentar.
  - **RF003.1:** Exigir nome do estabelecimento (até 150 caracteres), descrição (até 1000 caracteres) e endereço completo (rua, número, bairro, cidade e UF); permitir tipo de ocorrência livre (até 100 caracteres), data da ocorrência opcional e não futura, complemento e CEP opcionais.
  - **RF003.2:** Permitir o envio de até 5 anexos por denúncia, com limite de 50 MB por arquivo.
  - **RF003.3:** Permitir ao denunciante editar dados e adicionar/remover anexos até o início efetivo da fiscalização (`aguardando_fiscalizacao`), mesmo que já assumida por agente; após `em_fiscalizacao`, bloquear alterações até eventual reversão.
  - **RF003.4:** Ocultar do público os anexos de denúncias canceladas, mantendo-os visíveis aos agentes e reexibindo-os automaticamente em caso de reativação aprovada.
  - **RF003.5:** Notificar no aplicativo o agente responsável sempre que uma denúncia já assumida (ainda antes do início efetivo) for editada pelo denunciante.

- **RF004 – Cancelamento e reativação (Essencial):** Cancelar, reativar e solicitar reavaliação de denúncias.
  - **RF004.1:** Permitir cancelamento pelo denunciante somente antes do início efetivo da fiscalização (`aguardando_fiscalizacao`), mediante justificativa pública obrigatória de até 500 caracteres.
  - **RF004.2:** Permitir ao denunciante solicitar reativação de denúncia cancelada informando motivo público (até 500 caracteres), mudando a situação para `reativada` (bloqueada até decisão administrativa).
  - **RF004.3:** Limitar pedidos de reavaliação/reativação feitos pelo denunciante a no máximo 3 durante toda a existência da denúncia (sem reiniciar o contador; o registro inicial da denúncia não conta). Após `reativacao_recusada`, o denunciante só pode tentar novamente se ainda possuir saldo dentre os 3 pedidos.
  - **RF004.4:** Permitir ao administrador aprovar o pedido (retornando para `aguardando_fiscalizacao` sem agente e preservando histórico), recusar com justificativa pública até 500 caracteres (`reativacao_recusada`) ou reativar diretamente uma denúncia cancelada para `aguardando_fiscalizacao` (sem consumir a cota do denunciante).
  - **RF004.5:** Notificar o denunciante sobre aprovação ou recusa pelo aplicativo e por e-mail, registrando no histórico público data/hora, situação, justificativa e perfil responsável, sem expor identidade.

- **RF005 – Histórico público (Importante):** Disponibilizar o histórico público de denúncias sem necessidade de login.
  - **RF005.1:** Exibir todas as denúncias e situações (inclusive canceladas), apresentando dados públicos atuais e histórico cronológico de situações (sem expor alterações campo a campo e sem identificar denunciante ou agente).
  - **RF005.2:** Permitir filtros combináveis por nome parcial do estabelecimento, situação e período de registro (data início e fim), ordenação das mais recentes para as mais antigas, paginação de 10 registros por página, resumo com link para detalhes, botão de limpar filtros e mensagem informativa quando não houver resultados.

- **RF006 – Consulta de denúncias (Essencial):** Consultar informações e detalhes públicos das denúncias (e painel pessoal do denunciante).
  - **RF006.1:** Permitir busca e filtragem combinável (nome parcial, situação, período de registro), ordenação recente primeiro, paginação de 10 por página, limpeza de filtros e mensagem de ausência de resultados.
  - **RF006.2:** Na visualização detalhada pública, exibir informações atuais da denúncia, justificativas de situação, anexos não ocultos e resultado/descrição/medidas/data de atendimento concluído, ocultando sempre a identidade do denunciante, a identidade do agente e anexos cancelados.

### Vigilância Sanitária e Atendimento

- **RF007 – Área da Vigilância Sanitária (Essencial):** Gerenciar atribuições e fiscalizações sanitárias.
  - **RF007.1:** Listar denúncias por situação ordenadas das mais antigas para as mais recentes.
  - **RF007.2:** Permitir ao agente assumir denúncias em `aguardando_fiscalizacao` até o limite de 3 simultâneas, computando também pendências de transferência recebidas.
  - **RF007.3:** Permitir abandonar denúncia assumida antes do início efetivo com justificativa obrigatória (até 500 caracteres), liberando a vaga.
  - **RF007.4:** Permitir iniciar fiscalização mediante confirmação explícita, alterando a situação para `em_fiscalizacao`, bloqueando edição/cancelamento do denunciante e notificando o denunciante no aplicativo.
  - **RF007.5:** Permitir reverter o início da fiscalização até 3 vezes por denúncia com motivo obrigatório (até 500 caracteres), mantendo o mesmo agente, restaurando `aguardando_fiscalizacao` (e a edição/cancelamento pelo denunciante), registrando no histórico público (perfil, data e motivo) e notificando o denunciante.
  - **RF007.6:** Permitir solicitar transferência de denúncia `em_fiscalizacao` para outro agente ativo e elegível (abaixo do limite de 3), com motivo até 500 caracteres; o responsável original permanece até o aceite do destino e pode cancelar o pedido pendente (e qualquer pendência é cancelada antes da conclusão).
  - **RF007.7:** Disponibilizar visão "Minhas fiscalizações" (`aguardando_fiscalizacao` e `em_fiscalizacao`, mais antigas primeiro), notificar agentes sobre eventos atribuídos/alterados, liberar vaga e notificar agente quando o denunciante cancelar antes do início, e garantir acesso a anexos (inclusive ocultos) e histórico operacional sem nunca expor dados pessoais do denunciante.
  - **RF007.8:** Permitir ao agente consultar cadastros e licenças em sistema externo da Vigilância Sanitária sob demanda (via adaptador de integração).

- **RF008 – Atendimento (Essencial):** Registrar e concluir o atendimento de fiscalização.
  - **RF008.1:** Manter exatamente um atendimento por denúncia em `em_fiscalizacao`, permitindo salvar rascunho editável até a conclusão (preservado em caso de transferência).
  - **RF008.2:** Exigir resultado (`inconclusiva`, `nenhuma_irregularidade`, `irregularidade`, `solucionada`), descrição (até 5000 caracteres) e medidas administrativas de seleção múltipla (`nenhuma`, `advertencia`, `interdicao`, `fechamento`, `multa`), preenchendo agente responsável e data de conclusão automaticamente.
  - **RF008.3:** Aplicar consistência entre resultado e medidas: `nenhuma` não pode ser combinada com outras medidas; `inconclusiva` e `nenhuma_irregularidade` exigem exclusivamente `nenhuma`; `inconclusiva` exige justificativa na descrição; `irregularidade` com medida `nenhuma` exige explicação na descrição; `solucionada` exige explicação da resolução efetiva.
  - **RF008.4:** Ao validar e confirmar conclusão, bloquear definitivamente o atendimento (sem reabertura), mudar a denúncia para `fiscalizacao_concluida`, notificar o denunciante somente no aplicativo e compartilhar automaticamente resultado e medidas com o sistema externo da Vigilância Sanitária sem dados do denunciante.
  - **RF008.5:** Exibir ao público resultado, descrição, medidas e data de conclusão, sem identificar o agente.

### Relatórios e Administração

- **RF009 – Relatórios públicos (Importante):** Gerar e baixar relatórios públicos em PDF sem login.
  - **RF009.1:** Permitir filtros opcionais combináveis por período de registro, nome parcial do estabelecimento, situação e resultado da fiscalização; sem filtros, incluir todas as denúncias, inclusive canceladas.
  - **RF009.2:** Incluir resumo estatístico (totais, canceladas, concluídas, contagens por resultado, multas e fechamentos), contando `Solucionada` apenas quando o resultado for `solucionada` e contando medidas separadamente sem duplicar denúncias.
  - **RF009.3:** Detalhar apenas informações públicas (sem dados pessoais de denunciantes ou agentes nem anexos ocultos); quando não houver resultados para os filtros, impedir a geração do PDF, informar o usuário e permitir ajustar/limpar filtros.

- **RF010 – Administração e auditoria (Essencial):** Gerenciar acessos administrativos e preservar a trilha de auditoria.
  - **RF010.1:** Garantir que o primeiro administrador seja criado pela equipe técnica na implantação e permaneça protegido contra desativação.
  - **RF010.2:** Permitir a administradores ativos gerar códigos de autorização globais únicos (validade de 7 dias, uso único) para `agente` ou `administrador`, bem como cancelar códigos não utilizados com justificativa e auditoria.
  - **RF010.3:** Permitir aprovar, recusar e revogar contas de agentes com justificativa e notificação por e-mail quando aplicável, além de desativar e reativar outros administradores com justificativa (autodesativação permitida exceto ao primeiro administrador, executando logout imediato).
  - **RF010.4:** Permitir alteração e exclusão lógica de registros administrativos elegíveis dentro da janela de 24 horas (denúncias, atendimentos concluídos e auditoria seguem regras próprias), bem como restauração a qualquer tempo com justificativa.
  - **RF010.5:** Manter trilha de auditoria imutável registrando responsável, perfil, ação, registro afetado, data/hora, motivo e valores anteriores/novos quando aplicável, nunca registrando senhas ou códigos em claro. Restringir a auditoria completa a administradores ativos (agentes veem apenas histórico operacional; público não acessa).

---

## 6. Requisitos não funcionais

- **RNF01 (Facilidade de uso — Importante):** Interface intuitiva e alinhada aos fluxos de público (mobile-first) e de gestão (desktop/responsiva), em português do Brasil.
- **RNF02 (Facilidade de uso — Importante):** Mensagens claras de erro e indicação explícita do motivo da falha em formulários e operações de negócio.
- **RNF03 (Usabilidade — Importante):** Responsividade em celulares, tablets e computadores.
- **RNF04 (Confiabilidade — Essencial):** Preservar registros diante de falhas por meio de transações atômicas e persistência em PostgreSQL.
- **RNF05 (Desempenho — Importante):** Tempo de resposta adequado nas consultas e relatórios, utilizando índices apropriados (como índice na data de registro) e paginação de 10 itens por página.
- **RNF06 (Confiabilidade — Essencial):** Disponibilidade operacional sustentada por tratamento adequado de exceções e ambiente reproduzível.
- **RNF07 (Portabilidade — Importante):** Compatibilidade com os principais navegadores modernos sem dependência de plugins proprietários.
- **RNF08 (Usabilidade — Importante):** Acessibilidade para pessoas com deficiência (HTML semântico, labels associados, contraste adequado e navegação por teclado).
- **RNF09 (Confiabilidade — Essencial):** Integridade e consistência dos dados garantidas tanto na camada de aplicação (services) quanto no banco de dados (chaves primárias, estrangeiras, domínios, constraints `CHECK`/`UNIQUE` e triggers).

---

## 7. Requisitos de segurança

- **RS001 (Exposição de senhas):** Hash de senhas com `Argon2id` e salt individual; nunca armazenar ou exibir senhas em texto simples.
- **RS002 (Interceptação):** Suporte e configuração para HTTPS/TLS em produção (cookies `Secure`, `HttpOnly`, HSTS configurável), impedindo tráfego inseguro em ambiente publicado.
- **RS003 (Sessão abandonada):** Expiração por inatividade de **30 minutos** para usuário comum e **15 minutos** para agente e administrador, exigindo novo login e preservando rascunho de atendimento já salvo.
- **RS004 (Tentativas de senha):** Bloqueio de autenticação por senha por **15 minutos** após **5 falhas consecutivas**; recuperação por código permanece disponível e o contador é zerado após login bem-sucedido.
- **RS005 (Arquivos maliciosos):** Validação no servidor de tipo real (assinatura/MIME), extensão permitida e tamanho (até 50 MB), armazenamento protegido fora de execução direta e interface para scanner antivírus.
- **RS006 (Acesso indevido):** Autorização verificada no servidor em toda operação, view e URL; desativação ou revogação de conta invalida o acesso imediatamente.
- **RS007 (Perda de dados):** Estratégia documentada e rotinas de backup diário de banco e anexos com retenção de 90 dias, acesso restrito e verificação de restauração.
- **RS008 (Exposição do denunciante):** Separação e proteção dos dados de identificação do denunciante (sem exposição em views públicas, APIs/telas de agente, relatórios PDF ou históricos públicos; chaves separadas e criptografia em repouso documentada para implantação).
- **RS009 (Concorrência):** Operações críticas executadas em transações atômicas com bloqueio/validação no momento da persistência e rejeição clara de conflitos (ex.: dois agentes assumindo a mesma denúncia ou edição simultânea após início da fiscalização).
- **RS010 (SQL injection e XSS):** Uso de consultas parametrizadas (ORM / SQL parametrizado), validação estrita no servidor e escape automático de saída em templates.
- **RS011 (Incidentes não rastreados):** Registro protegido de logs de falhas de autenticação, bloqueios de senha e acessos negados com data/hora e conta quando disponível, sem segredos.
- **RS012 (Abuso de códigos):** Códigos com validade definida, uso único quando aplicável, limite de 3 tentativas por código e limite de 5 solicitações/hora por e-mail.
- **RS013 (Manipulação de auditoria):** Trilha de auditoria imutável (somente inserção e leitura no sistema e nas permissões de banco), sem `UPDATE` ou `DELETE`.

---

## 8. Conciliação com a Proposta SQL (`SafeFood_Banco_de_Dados.pdf`)

Ao confrontar `SafeFood_Requisitos_Final(1).docx` com a proposta inicial de banco de dados (`SafeFood_Banco_de_Dados.pdf`), aplicam-se os seguintes ajustes obrigatórios que serão detalhados nas specs e migrations:

1. **Ocultação da identidade do agente no público (`RF006`, `RF008` vs wireframe de `RF006`):** O wireframe ilustrativo de `RF006` mostrava `"Agente: João Lima"`, mas os requisitos textuais (`RF006.2` e `RF008.10`) e a `vw_consulta_publica` proíbem exibir a identidade do agente ao público. Prevalece a ocultação total (tanto denunciante quanto agente).
2. **Cancelamento permitido apenas antes do início efetivo (`RF004.1`):** A regra é garantida nos services e validada por transição de estado (`aguardando_fiscalizacao` -> `cancelada`; bloqueado em `em_fiscalizacao`).
3. **Auditoria imutável (`RF010.5`, `RS013`):** Além das permissões `GRANT SELECT, INSERT` para `safefood_admin`, a aplicação e trigger de banco bloquearão qualquer `UPDATE` ou `DELETE` na tabela `auditoria`.
4. **Tabelas adicionais exigidas pelos requisitos finais:** A proposta SQL inicial não contemplava tabelas para:
   - **Códigos temporários de verificação (`RF001`, `RF002`, `RS012`)**: confirmação de e-mail (5 min), login por código (5 min) e recuperação de senha (15 min), com controle de tentativas e limite por hora;
   - **Notificações no aplicativo (`RF003`, `RF004`, `RF007`, `RF008`)**: avisos de edição ao agente, início/reversão/conclusão de fiscalização ao denunciante, e aprovações/recusas;
   - **Transferência de fiscalização entre agentes (`RF007.6`)**: registro de solicitações pendentes, aceitas, recusadas ou canceladas para contabilização do limite de 3 simultâneas.
5. **Regras de autorização no cadastro (`RF001` vs `RF010`):** Conta criada com código de autorização válido torna-se `ativo` imediatamente após confirmação de e-mail; contas ainda sem e-mail confirmado permanecem `pendente`.
6. **Exclusão lógica e restauração de registros administrativos (`RF010.5`–`RF010.6`):** Os registros administrativos elegíveis devem suportar marcação lógica de exclusão/inativação com controle de janela de 24h e restauração auditada.
7. **Estabelecimentos na denúncia vs wireframe "Empresas" (`RF003` vs `RF010`):** Mantém-se o modelo do DOCX e do SQL com `nome_estabelecimento` e endereço diretamente na denúncia.
8. **Compatibilização com Django Auth e Migrations:** Como o sistema usará Django + PostgreSQL, o modelo customizado de usuário compatibilizará os campos do domínio (`nome_completo`, `cpf`, `email`, `perfil`, `status_conta`, `email_confirmado`, `primeiro_admin`, `data_cadastro`) com as exigências do `AbstractBaseUser`/`PermissionsMixin` e hash `Argon2id`, mantendo o script SQL consolidado atualizado com as migrations e os 4 papéis PostgreSQL.

---

## 9. Fora do escopo desta versão

- Módulo próprio de cadastro/CRUD de **Empresas** exibido de forma ilustrativa no wireframe de `RF010` (os estabelecimentos são informados diretamente na denúncia em `RF003`).
- Integração real em produção com webservices externos da Vigilância Sanitária (sem endpoints/credenciais fornecidos — mantida interface/adaptador com modo simulado documentado).
- Envio real por servidor SMTP comercial sem credenciais configuradas no ambiente (mantido backend configurável por `.env` com fallback local de console/arquivo para desenvolvimento e demonstração).
- Scanner antivírus externo em daemon dedicado (ex.: ClamAV) sem serviço provisionado (mantida validação rigorosa de assinatura/MIME/extensão/tamanho + interface de scanner).
- Aplicativo mobile nativo separado (a interface web é responsiva para mobile e desktop).

---

## 10. Critérios de conclusão e aceite

1. **PRD e Documentação:** `prd.md`, `docs/arquitetura.md`, `docs/specs/*.md` e `docs/adr/*.md` completos e consistentes entre si e com o script SQL PostgreSQL.
2. **Funcionalidades ponta a ponta:** Fluxos `RF001` a `RF010` operacionais via interface web (superando o mínimo de 7 funcionalidades da `AV03`), seguindo MVT com CBVs herdando de `django.views.View` e regras de negócio isoladas em services.
3. **Banco de dados PostgreSQL:** Tabelas com as quatro integridades, trigger contra `data_ocorrencia` futura em `INSERT`/`UPDATE`, índice em `data_registro`, papéis PostgreSQL com permissões diferenciadas e view pública `vw_consulta_publica` sem dados do denunciante nem do agente.
4. **Privacidade e Segurança:** Verificação automatizada garantindo que consultas públicas, detalhes públicos, visão do agente e relatórios PDF não exponham identidade do denunciante (e público/PDF também não exponham agente), além de auditoria imutável e senhas com `Argon2id`.
5. **Qualidade e Verificação:** Testes automatizados cobrindo fluxos principais, regras de negócio, permissões, concorrência básica e erros críticos passando integralmente.
6. **Entrega:** Código-fonte versionado pronto para repositório público (GitHub/GitLab), script SQL atualizado, `.env.example` sem segredos, documentação dos pilares de POO no código e guia de execução/demonstração.

---

## 11. Pendências e dependências externas

- **Credenciais de e-mail (SMTP):** Necessárias apenas para envio real externo; em ambiente local utiliza backend de desenvolvimento configurável via `.env`.
- **Interfaces externas da Vigilância Sanitária (`RF007.8`, `RF008.4`):** Dependem de URL, protocolo e credenciais do órgão parceiro; avançará até adaptador de integração + registro de tentativa/resultado simulado e auditado.
- **Serviço de antivírus (`RS005`) e infraestrutura TLS/Backup (`RS002`, `RS007`):** Dependem de provisionamento de infraestrutura de produção; validados por adaptador/configuração e documentação operacional.
- **Ambiente PostgreSQL local para execução da Etapa 4:** A verificar disponibilidade de instância PostgreSQL/Docker na máquina de desenvolvimento antes da execução dos testes contra o banco.
