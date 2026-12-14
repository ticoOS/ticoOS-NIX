# Changelog

Todas as mudanças notáveis do ticoOS. Formato baseado em
[Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/).

## [Não lançado]

### Adicionado
- ISO: ferramentas de build (`stdenv`, `kmod`, `cpio`, `gzip`, `xz`, `zstd`,
  microcódigo, `dbus`, etc.) embutidas em `isoImage.storeContents` e listadas em
  `/etc/ticoos/build-deps`, como base para reconstruir o glue do sistema de
  destino sem rede. Espaço mínimo sobe para 20 GiB. A instalação **totalmente
  offline** ainda não está completa (faltam fontes e *fixed-outputs* do grafo de
  build).
- CI: workflow de integração que avalia o flake e faz *dry-run* da ISO e da VM
  em push/PR.

## [0.1.2] - 2026-12-12

### Adicionado
- ISO embute o closure de referência do sistema e o pré-instala no destino
  antes do `nixos-install` (instalação disco→disco).
- `ticoOSupdate` reescrito em Python (`writePython3Bin`), com `--help`,
  `--version`, `--dry-run`, `--yes` e `--rollback`.

### Corrigido
- Merge da branch `stable` (README do site, `cava`, programas do ticoOS).

[0.1.2]: https://github.com/ticoOS/ticoOS/releases/tag/v0.1.2
