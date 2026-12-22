# Machine
This repository contains scripts and configuration files for setting up and managing the software and containerized applications I use on my Fedora desktop.
## Fedora Setup
The `fedoraSetup.sh` is a script for automating the installation and configuration of Fedora on my machine. This includes setting up the desktop environment, installing software, and configuring system settings.
## Scripts
The `scripts` directory contains various scripts for automating tasks and managing my Fedora desktop.
## Ansible
The `ansible` directory sets up and maintains the podman apps (Ollama with Open WebUI, and the VPN downloader), each running rootless as its
own user, plus what they need on the host: podman, the data disk and the NVIDIA container toolkit.
See the [Ansible README](ansible/README.md).
