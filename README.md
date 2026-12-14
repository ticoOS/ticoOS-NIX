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

## Site

ticoos.github.io

## Versão

BETA — versão atual em [`VERSION`](./VERSION).
