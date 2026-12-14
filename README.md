# ticoOS NIX

Configuração compartilhada do ticoOS: NixOS + Hyprland + Home Manager.

## Atualizar o ticoOS

Em um sistema instalado com a ISO recente:

```bash
sudo ticoOSupdate
```

Opções:

```bash
sudo ticoOSupdate --dry-run
sudo ticoOSupdate --rollback
```

O comando atualiza o input `ticoos` do flake local e reconstrói o sistema com
`nixos-rebuild switch`. A geração anterior continua disponível no boot.

> **Importante:** rode sempre a partir de `/etc/nixos`
> (`sudo nixos-rebuild switch --flake /etc/nixos#ticoOS` ou `sudo ticoOSupdate`).
> **Nunca** rode `nixos-rebuild` de dentro de `/etc/nixos/ticoos`: o host
> `ticoOS-dev` de lá é apenas um exemplo e usa hardware fictício, o que instala
> um sistema que não inicializa.

## Estrutura

- `modules/`: configuração compartilhada do sistema.
- `hosts/ticoOS/`: exemplo de configuração local (`ticoOS-dev`; hardware, boot, GPU, usuário).
- `iso/`: configuração da ISO e instalador Calamares.
- `vm.nix`: alvo de máquina virtual para testes.
- `home.nix`: configuração do usuário via Home Manager.

## Testes

Pré-requisitos: Linux com `/dev/kvm` (senão cai para emulação TCG), `python3` e
`qemu-system-x86_64` no `PATH` (ou `QEMU=/caminho/do/qemu`).

```bash
nix flake check --no-build          # avaliação (roda no CI)
tests/vm_smoke.py                   # constrói .#vm-headless e valida o boot via QEMU Guest Agent
tests/iso_smoke.py --iso /caminho.iso  # valida sessão live + Calamares (ou constrói .#iso)
```

Os scripts verificam a versão, o usuário e o `multi-user.target` (VM) e que
Hyprland/Calamares subiram (ISO). Em caso de falha, mantêm log e captura de tela
em `/tmp/ticoos-*-smoke-*`.

## Site

ticoos.github.io

## Versão

BETA — versão atual em [`VERSION`](./VERSION).
