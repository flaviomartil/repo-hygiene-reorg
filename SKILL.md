---
name: repo-hygiene-reorg
description: Limpa artefatos de IA, código morto, bancos locais, mídia duplicada e dados privados de infraestrutura/PII em repositórios Git, reorganizando documentos relevantes em docs/ ou extraindo-os para um novo repositório de documentação antes do force-push. Usar quando o usuário pedir para tirar lixos de IA do repo, limpar histórico com git-filter-repo, remover sobras/código morto, preparar repositório para colaborador ou separar docs em outro repo.
---

# Limpeza, Reorganização e Higienização de Repositório (`repo-hygiene-reorg`)

Workflow seguro e reversível para auditar um repositório inteiro, separar o runtime vivo das sobras acumuladas, encaminhar documentos úteis (em `docs/` no próprio repo ou em um novo repositório `<repo>-docs`), purgar o restante do histórico Git com `git-filter-repo` e validar antes de qualquer `force-push`.

## Fase 0. Backup e isolamento obrigatório

1. Verifique o estado do repositório alvo (`git status -sb`, `git worktree list`, branches e tags remotas).
2. Crie um backup completo antes de qualquer alteração:
   ```bash
   mkdir -p /tmp/repo-hygiene-backup
   git -C <repo> bundle create /tmp/repo-hygiene-backup/<repo>-pre-scrub.bundle --all
   git -C <repo> bundle verify /tmp/repo-hygiene-backup/<repo>-pre-scrub.bundle
   ```
3. **Nunca** execute `git-filter-repo` dentro do repositório de trabalho principal se houver worktrees anexadas ou alterações não comitadas. Faça um clone standalone de um único branch a partir do bundle:
   ```bash
   git clone --branch <default-branch> --single-branch \
     /tmp/repo-hygiene-backup/<repo>-pre-scrub.bundle /tmp/repo-hygiene-work
   ```
4. Verifique onde `git_filter_repo` está instalado. Se o `python3` padrão for diferente da versão em que o pacote foi instalado, exporte o `PYTHONPATH` correspondente (por exemplo `PYTHONPATH=~/.local/lib/python3.X/site-packages`).

## Fase 1. Inventário e fronteira do runtime (somente leitura)

Rode o auditor da skill sobre o clone de trabalho:

```bash
python3 scripts/audit-repo-hygiene.py \
  --repo /tmp/repo-hygiene-work --inventory
```

Classifique todos os arquivos rastreados e caminhos históricos em 5 grupos, **preservando sempre funcionalidades reais de IA do produto** (por exemplo clientes LLM da aplicação, variáveis de API esperadas pelo backend e seus testes):

1. **Artefatos de IA, agentes e linters:** `.agents/`, `.claude/`, `.codex/`, `.cursor/`, `.gemini/`, `.windsurf/`, `.token-optimizer/`, `skills/`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `SKILL.md`, `*.zip` de skills, relatórios `AI-AUDIT*`, `HANDOFF*`, `CHECKPOINT*`, `ORCHESTRATION*`, comentários de lint de IA (`Hallmark`, `taste-skill-ignore`, `pre-emit critique`), prefixos de CLI (`rtk proxy`) e caminhos locais (`/Users/<user>/...`, `/home/<user>/...`).
2. **Código legado morto e dados locais:** protótipos antigos, diretórios de build ou frontend abandonados que não são importados nem pelo entrypoint nem pelo `Dockerfile`, scripts obsoletos de testes antigos e arquivos `*.db`, `*.db-wal`, `*.db-shm`, `*.sqlite*` versionados por engano.
3. **Mídia, capturas e catálogos duplicados:** `screenshots*`, `captures*`, `prints*`, `.mp4`, `.zip` de capturas, manifestos e JSONs de catálogo visual sem uso em runtime.
4. **Documentação de rodadas, specs e insumos de avaliação:** relatórios de entrega, contratos, atas, áudios, PDFs e manuais de referência que têm valor histórico ou de avaliação, mas poluem a raiz ou o repositório de código.
5. **Privacidade e infraestrutura interna (quando houver colaborador externo):** nomes de pessoas ou clientes reais em fixtures de teste, IPs de servidores, hostnames internos, IDs de painéis de deploy, túneis ou orquestradores e credenciais antigas em commits históricos.

Para validar com precisão o que realmente está vivo em projetos JS/Node sem bundler, trace o grafo transitivo de imports a partir dos entrypoints (`server.mjs`, `index.html`, `Dockerfile`, `.dockerignore` e testes ativos) antes de propor remoções.

## Fase 2. Triagem com o usuário (3 destinos possíveis)

Antes de alterar o histórico, apresente um resumo objetivo com contagens e tamanhos (MB) e peça confirmação para três decisões:

1. **Destino de cada categoria ou grupo de documentos:**
   - **Deletar de vez (árvore + histórico):** remover de todos os commits com `git-filter-repo --invert-paths`.
   - **Reorganizar em `docs/` no próprio repositório:** mover documentos relevantes para `docs/` (padronizando nomes), higienizar rastros de IA/PII/infra, remover links quebrados e reescrever um `README.md` enxuto refletindo apenas o runtime real.
   - **Extrair para um novo repositório de documentação (`<repo>-docs`):** preservar apenas os documentos e insumos escolhidos em um repositório separado antes de removê-los do repositório de código.
2. **Escopo no remoto:**
   - Reescrita de histórico com `git-filter-repo` preservando commits de produto (ou squash único, se preferir).
   - Remoção de branches antigas no remoto e limpeza da descrição do repositório.
3. **Gate antes do `force-push`:**
   - Confirmar se deseja publicar em uma branch temporária (`preview/clean-repo`) e/ou subir o servidor local (em porta acessível na rede local ou VPN/Tailscale se for testar de outra máquina) antes de sobrescrever a branch principal.

## Fase 3. Execução isolada

### 3A. Se houver extração para um novo repositório `<repo>-docs`

Execute **antes** de purgar o histórico do repositório principal:

1. Faça um segundo clone a partir do mesmo bundle (`/tmp/repo-hygiene-docs`).
2. Liste os caminhos que devem ir para o repositório de docs em `docs-keep.txt` e rode `git-filter-repo --paths-from-file docs-keep.txt --prune-empty always --force` (ou crie um snapshot limpo organizado em `docs/`, `insumos/`, etc.).
3. Higienize eventuais rastros de IA ou credenciais nesses documentos e rode `--audit-history`.
4. Crie o novo repositório privado (`gh repo create <owner>/<repo>-docs --private`), envie o conteúdo e confirme por readback (`gh api repos/<owner>/<repo>-docs/contents`) antes de removê-los do repo principal.

### 3B. Limpeza e reorganização do repositório principal

1. No clone `/tmp/repo-hygiene-work`, aplique `git_filter_repo.RepoFilter` com:
   - `--invert-paths --paths-from-file paths_to_purge.txt --prune-empty always --force`.
   - `message_callback`: limpar mensagens de commit que citem skills, worktrees (`wt1`, `wt-`), ferramentas/modelos de IA, `anti-slop`, `Co-Authored-By:` / `Generated with` ou dados de infra privados.
   - `blob_callback`: pular binários (`if b"\x00" in blob.data: return`), remover comentários de lint de IA (aceitando espaços/indentação à esquerda), prefixos de CLI (`rtk proxy`), caminhos locais (`/Users/...`, `/home/...`), credenciais antigas em blobs históricos, e versões antigas de `README.md` ou docs que ficaram com headings diferentes ao longo do histórico.
2. Se for manter ou reorganizar arquivos em `docs/`: faça os `git mv`, limpe links quebrados, ajuste `.gitignore` e reescreva `README.md` descrevendo apenas o sistema e a estrutura reais.
3. Rode `git gc --prune=now --aggressive` e verifique `git count-objects -vH` e `git ls-files | wc -l`.

## Fase 4. Gate de verificação (antes do `force-push`)

1. **Auditoria completa do histórico:**
   ```bash
   python3 scripts/audit-repo-hygiene.py \
     --repo /tmp/repo-hygiene-work --audit-history
   ```
   Se quiser validar termos específicos do cliente ou infraestrutura, adicione `--extra-regex "<padrao>"`. O comando precisa sair com código `0` (`PATH_HITS=0`, `MSG_HITS=0`, `BLOB_HITS=0`).
2. **Testes do projeto:** rode build, lint e suítes automatizadas no clone limpo (usando banco temporário fora do repo). Se algum teste legado falhar, rode o mesmo teste no repositório original antes de concluir: só libere se a falha já era pré-existente e não veio da remoção de arquivos.
3. **Pré-visualização para o usuário (quando solicitada):**
   - Push para branch temporária: `git push --force origin HEAD:refs/heads/preview/clean-repo`.
   - Suba a aplicação localmente com banco temporário em `/tmp/` (se precisar acessar de outra máquina na LAN ou VPN, escolha uma porta já liberada no firewall e valide `/api/health` nos IPs externos antes de avisar o usuário).
   - Aguarde o "ok" explícito antes da Fase 5.

## Fase 5. Cutover, limpeza e readback

1. Envie a branch principal limpa e remova branches obsoletas (incluindo `preview/clean-repo`):
   ```bash
   git -C /tmp/repo-hygiene-work push --force origin HEAD:refs/heads/<default-branch>
   git -C /tmp/repo-hygiene-work push origin --delete preview/clean-repo <branches-antigas...>
   ```
2. Atualize a descrição do repositório (`gh repo edit <owner>/<repo> --description "..."`) se ela mencionar termos removidos.
3. Sincronize o clone local principal **somente** após confirmar `git status --porcelain` vazio, sem tocar em worktrees separadas:
   ```bash
   git -C <repo> fetch --prune origin
   git -C <repo> reset --hard origin/<default-branch>
   ```
4. Encerre qualquer servidor de preview temporário, remova `/tmp/repo-hygiene-work` e bancos de teste, mantendo o arquivo `.bundle` de backup caso o usuário precise recuperar algo depois.
5. Confirme por readback via `gh api repos/<owner>/<repo>/branches` e `git -C <repo> status -sb` que apenas as branches esperadas existem no SHA final.

## Armadilhas comuns

- **`git-filter-repo` remove `origin`:** sempre leia/reconfigure o remote antes do `push`.
- **Ordem de substituição no `blob_callback`:** substitua padrões específicos (como caminhos de ferramentas locais em `~/.<tool>/...`) **antes** de normalizar `/Users/<user>/` para `~/`, ou use regex que aceite qualquer prefixo.
- **Indentação e versões antigas no histórico:** comentários indentados em HTML/templates ou cabeçalhos antigos de `README.md` só aparecem ao auditar **todos os blobs históricos**, não apenas o `HEAD`.
- **Segredos antigos em commits intermediários:** código que já foi apagado em um commit posterior continua acessível no histórico até passar pelo `blob_callback` ou `--invert-paths`.
- **Testes browser fora do repo:** em clones limpos sem `node_modules`, scripts Playwright podem exigir a variável de ambiente do projeto indicando onde está o módulo `playwright` compatível com o navegador local.
