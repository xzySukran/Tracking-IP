#!/bin/bash
# Installer untuk Debian/Ubuntu/Kali (apt)
set -e

# Warna untuk output
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Pindah ke folder script, supaya bisa dijalankan dari folder mana pun
cd "$(dirname "$0")"

echo -e "${GREEN}Memulai proses instalasi...${NC}"

if python3 -c "import requests" &> /dev/null
then
    echo -e "${GREEN}Python3 dan requests sudah terinstall.${NC}"
else
    # requests dipasang lewat apt, karena pip3 install ditolak di
    # Debian 12+/Ubuntu 23.04+ (externally-managed-environment)
    echo -e "${GREEN}Menginstall Python3 dan requests...${NC}"
    sudo apt update
    sudo apt install -y python3 python3-requests

    if ! python3 -c "import requests" &> /dev/null
    then
        echo -e "${RED}Instalasi gagal: requests tidak bisa dipakai oleh $(command -v python3).${NC}" >&2
        exit 1
    fi
fi

chmod +x tracking_IP.py

echo -e "${GREEN}Instalasi selesai! Jalankan program dengan perintah: python3 tracking_IP.py${NC}"
