# repo-hygiene-reorg

Skill e script de auditoria para limpar repositórios Git de ponta a ponta antes de publicar, abrir para colaboradores ou consolidar a base de código.

## O que esta skill resolve

Ao longo de ciclos rápidos de desenvolvimento com agentes e ferramentas locais, repositórios costumam acumular artefatos que não pertencem ao produto:

- Arquivos de configuração, prompts, skills e relatórios de agentes/linters (`.agents/`, `.claude/`, `.codex/`, `.cursor/`, `AGENTS.md`, `CLAUDE.md`, comentários inline de lint, etc.).
- Código legado sem importadores reais, protótipos descartados e bancos SQLite locais versionados por engano.
- Diretórios pesados de screenshots, vídeos, ZIPs e catálogos visuais duplicados.
- Documentos de rodadas anteriores ou insumos de avaliação que precisam ser removidos, organizados em `docs/` ou extraídos para um repositório separado.
- Nomes reais em fixtures de teste, IPs de servidores, hostnames internos e credenciais antigas ainda acessíveis no histórico do Git.

## Os 3 destinos suportados na triagem

| Destino | Quando usar | Efeito |
|---|---|---|
| **Deletar de vez** | Lixo de IA, código morto, mídia duplicada, bancos locais, segredos antigos | Removido da árvore atual e purgado de todos os commits com `git-filter-repo` |
| **Reorganizar em `docs/`** | Documentação técnica, operacional ou de avaliação útil para o time | Movido/padronizado em `docs/`, higienizado de rastros privados e referenciado no `README.md` |
| **Extrair para `<repo>-docs`** | Manuais extensos, atas, áudios e relatórios históricos que devem sair do repo de código | Filtrado para um repositório privado separado com readback antes da purga no repo principal |

## Requisitos

- `git`
- `python3` (sem dependências externas para o auditor)
- [`git-filter-repo`](https://github.com/newren/git-filter-repo) (para reescrita de histórico)
- [`gh` CLI](https://cli.github.com/) (opcional, para criar `<repo>-docs`, limpar branches/descrição e confirmar readback no GitHub)

## Instalação

Clone no diretório de skills do seu agente (ou em `~/.agents/skills/` e crie symlinks para cada CLI):

```bash
git clone <url-deste-repositorio> ~/.agents/skills/repo-hygiene-reorg
chmod +x ~/.agents/skills/repo-hygiene-reorg/scripts/audit-repo-hygiene.py
```

Para expor em múltiplos clientes (exemplos):

```bash
ln -sfn ~/.agents/skills/repo-hygiene-reorg ~/.claude/skills/repo-hygiene-reorg
ln -sfn ~/.agents/skills/repo-hygiene-reorg ~/.codex/skills/repo-hygiene-reorg
ln -sfn ~/.agents/skills/repo-hygiene-reorg ~/.gemini/config/skills/repo-hygiene-reorg
```

## Uso

### Com o agente

Peça diretamente no chat citando a skill:

- *"Usa a skill `repo-hygiene-reorg` para limpar os lixos de IA e código morto deste repo."*
- *"Roda a `repo-hygiene-reorg`, move os docs de avaliação para `<repo>-docs` e limpa o histórico antes do force-push."*

### Script auditor standalone

Inventário somente leitura da árvore atual (categorias, tamanhos em MB, worktrees, rastros de IA, IPs/caminhos locais e e-mails):

```bash
python3 scripts/audit-repo-hygiene.py --repo /caminho/do/repo --inventory
```

Auditoria completa do histórico (caminhos, mensagens de commit, autores e todos os blobs não binários):

```bash
python3 scripts/audit-repo-hygiene.py \
  --repo /caminho/do/repo \
  --audit-history \
  --ref main \
  --extra-regex "dominio-privado\.local|10\.0\.0\.|Nome Real"
```

O modo `--audit-history` retorna código `0` apenas quando `PATH_HITS=0`, `MSG_HITS=0` e `BLOB_HITS=0`.

## Guardrails do fluxo

1. **Backup obrigatório:** cria e verifica um `git bundle --all` antes de qualquer alteração.
2. **Proteção a worktrees:** nunca executa `git-filter-repo` no diretório principal quando há worktrees anexadas ou alterações pendentes.
3. **Gate de revisão pré-force-push:** permite validar tudo via branch temporária (`preview/clean-repo`) e preview local antes de sobrescrever a branch principal.
4. **Preservação de features reais:** separa ferramentas de desenvolvimento usadas pelo agente de integrações legítimas da aplicação (como chamadas de API de IA do próprio produto).
