# Machine (Ansible)

YAML orchestrates, Python does the logic. Each podman app runs as its **own unprivileged user**.
This is a first slice: podman host, NVIDIA container toolkit, ollama, vpn-downloader.
`fedoraSetup.sh` (dnf, Flatpak, Bluetooth, Tailscale, ...) is not ported yet and should become more roles in the same shape.

## Use
```bash
sudo dnf install -y ansible-core
ansible-galaxy collection install -r requirements.yml
# set podman_disk_uuid in host_vars/orca/main.yml (lsblk -f)

ansible-playbook site.yml --syntax-check
ansible-playbook site.yml -K --check --diff    # preview (use on an already-provisioned machine)
ansible-playbook site.yml -K                   # apply; asks for any app secret that does not exist yet
ansible-playbook site.yml -K --tags ollama     # one app
```
**Upgrading a container:** change the `Image=` tag in the quadlet, commit, run the playbook. The image is pulled and only that app restarts.
**Fresh machine:** run once with `--skip-tags nvidia,ollama`, reboot (the NVIDIA driver needs it), then run again.
**Tests:** `python3 -B -m unittest discover -s tests`

## One user per app
| App | User | uid | subuid/subgid range | Data |
| --- | --- | --- | --- | --- |
| ollama | `svc-ollama` | 2001 | 200000 +65536 | `/mnt/podman/ollama/.data` |
| vpn-downloader | `svc-vpn-downloader` | 2002 | 265536 +65536 | `/mnt/podman/vpn-downloader/.data` |

uid and subuid range are **pinned**, so files on the data disk keep their owner after a reinstall. App users have a `nologin`
shell, and `podman_host` adds an SDDM drop-in that hides such accounts from the login screen. (Plasma Login Manager currently ignores
hide settings; if you switch to it, moving the app users below uid 1000 is the reliable alternative.) Ranges must not overlap each other or
any existing user: check `cat /etc/subuid` before the first run. Home is `/home/<user>`, so images live on the system disk; only `.data` is on `/mnt/podman`.
A data folder owned by a container's non-root user is listed as `{name, uid}` with the uid inside the container (Transmission's
`downloads` and `config`: 911), so the role gives it the matching host uid and never fights the container over ownership.
`upload-media` copies finished downloads as you, so `vpn_downloader` gives your account (`vpn_downloader_download_reader` in
`host_vars`) read access through its folders with an ACL; nobody else gets in.
Each user also gets its own `~/.config/containers/storage.conf`. This matters: orca's `/etc/containers/storage.conf` sets `graphRoot = "/mnt/podman"` for
everyone, which would make every app user share one podman database (the smoke test caught this). That system setting is not managed here; once the apps have moved,
decide whether to keep it for your own podman, and note that `podman_host` makes `/mnt/podman` root-owned, so your own podman can no longer use it as a graph root.

Debug an app as its user: `sudo -u svc-ollama env XDG_RUNTIME_DIR=/run/user/2001 bash` (run it from `cd /`) then `systemctl --user status ollama.service`, `podman ps`, `journalctl --user -u ollama.service`.

## Reaching the apps
Every published port listens on `127.0.0.1` only, never on your LAN (a test enforces this). The ports listed in `host_vars`
(`ollama_tailnet_ports`, `vpn_downloader_tailnet_ports`) are forwarded to your tailnet with `tailscale serve`, so your devices use
Ollama at `http://orca:11434`, Open WebUI at `http://orca:8080` and Transmission at `http://orca:9091`. Your Tailscale ACL, kept
outside this repo, decides who may connect. After each run, images that no quadlet pins any more are removed.

## Secrets
Secrets are not stored in this repo. On each run, every app user's podman secrets are checked; any that are missing are asked for
(typing is hidden) and saved straight into that user's podman store. Runs where everything exists ask nothing. To change a value,
remove the secret and run again: `sudo -u svc-ollama env XDG_RUNTIME_DIR=/run/user/2001 podman secret rm ollama-webui-password` (from `cd /`).
Prompts need a terminal; a non-interactive run that finds a missing secret stops with a clear message instead of saving an empty one.

## GPU
Podman finds the GPU through a CDI spec. `nvidia-cdi-refresh` (part of the toolkit) writes it to `/var/run/cdi/nvidia.yaml` at boot and when the driver
changes; the `nvidia` role only enables that and removes hand-made copies from `/etc/cdi`. Don't generate specs by hand and don't set `cdi_spec_dirs` in any
`containers.conf`: a stale spec naming `/dev/dri/card0`, after the card had become `card1`, is what stopped Ollama in December 2026.

## Layout
- `roles/rootless_app`: generic role (user, linger, dirs, quadlets, secrets, image pull, start, restart-on-change). Called by each app role.
- `roles/ollama`, `roles/vpn_downloader`: thin; they only set values. Quadlets are in `files/quadlets/`, unchanged from the old repo.
- `library/ollama_models.py` replaces `ollama-init.service`.
- `lookup_plugins/quadlets.py` reads `Image=` and unit names from the quadlet files, so the tag is written in one place only.
- `filter_plugins/podman_apps.py` builds the directory lists.

## Moving from the old setup
Once, in this order. Everything before step 3 can be undone.
1. Preview: `ansible-playbook migrate.yml -K --check` (how many files would change owner) and
   `ansible-playbook site.yml -K --tags podman_host --check --diff` (fstab should stay as it is).
2. As your user, stop and disable the old units (pods, containers, `ollama-init`, `ollama-prune.timer`) and move their links
   out of `~/.config/containers/systemd`, `~/.config/systemd/user` and its `*.target.wants` folders into a backup folder.
3. `ansible-playbook migrate.yml -K`: each app's `.data` goes to its user by numeric id. Your uid becomes the app's uid, and your
   subuid range becomes the app's, so files written by non-root users inside a container (Transmission's) keep working.
4. `ansible-playbook site.yml -K`: creates the users, asks for each app's secrets, pulls the images and starts everything.
5. Check each app as its user (`podman ps`), the web UIs, and Ollama's `inference compute` line naming the GPU.
Afterwards, `cleanup-old-setup.yml` (preview with `--check --diff`) removes the old storage in `/mnt/podman`, resets your own podman
and deletes the old helper folders and config files.

## Known limits
- `--check` needs the users to exist, so it is for machines that were already provisioned once.
- Quadlets removed from the repo are not removed from the machine (copy, not sync). Delete them from `~/.config/containers/systemd` by hand.
- Changing a user's subuid range after containers exist needs `podman system migrate` as that user.
- Tested on orca (Fedora 45, ansible-core 2.22) with a throwaway app, including secret prompts and GPU access as an app user.
