# 🛡️ Wazuh Homelab

Déploiement local d'une plateforme SIEM/XDR open source Wazuh pour la détection
d'intrusions, la surveillance des endpoints et l'analyse des menaces.

## 🎯 Objectifs

- Déployer une stack Wazuh complète en environnement local via Docker
- Surveiller un endpoint Linux en temps réel
- Détecter des attaques réelles (bruteforce SSH, File Integrity Monitoring)
- Documenter une investigation de bout en bout

## 🏗️ Architecture

| Composant | Rôle | Port |
|---|---|---|
| Wazuh Manager | Collecte et analyse des logs | 1514, 1515, 55000 |
| Wazuh Indexer | Stockage des alertes (OpenSearch) | 9200 |
| Wazuh Dashboard | Interface web de visualisation | 443 |
| Wazuh Agent | Surveillance de la machine locale | - |

## 🗺️ Schéma d'architecture
```mermaid
graph TD
    A[🖥️ Machine locale<br/>Agent-Wazuh] -->|Logs & Events<br/>Port 1514| B[🛡️ Wazuh Manager<br/>Port 1514/1515]
    B -->|Indexation<br/>Port 9200| C[🔍 Wazuh Indexer<br/>OpenSearch]
    C -->|Visualisation<br/>Port 443| D[📊 Wazuh Dashboard<br/>https://localhost]
    B -->|Alertes critiques| E[🤖 Script Python<br/>discord_alert.py]
    E -->|Webhook| F[💬 Discord<br/>#alertes-wazuh]

    subgraph Docker [🐳 Docker - Single Node]
        B
        C
        D
    end

    subgraph Attaques simulées
        G[🔓 Hydra<br/>Bruteforce SSH] -->|Port 22| A
        H[🔍 Nmap<br/>Scan de ports] -->|Réseau| A
        I[⚡ Sudo<br/>Escalade privilèges] -->|Local| A
    end

    subgraph GitLab CI/CD
        J[📋 validate-rules<br/>Validation XML]
        K[📁 validate-structure<br/>Structure projet]
        L[📝 validate-docs<br/>Qualité docs]
    end
```

## 🚀 Installation

Voir le guide complet → [docs/installation.md](docs/installation.md)
```bash
# Cloner le dépôt
git clone git@gitlab.com:anaxis-group/wazuh.git
cd wazuh

# Générer les certificats
cd wazuh-docker/single-node
docker compose -f generate-indexer-certs.yml run --rm generator

# Lancer la stack
docker compose up -d
```

## 🔍 Cas d'usage documentés

### 1. Détection bruteforce SSH

Simulation d'une attaque bruteforce avec Hydra sur le port SSH local.
Wazuh a détecté **80 tentatives d'authentification** en moins d'une minute
et les a corrélées avec les techniques MITRE ATT&CK :

- T1110 — Brute Force
- T1110.001 — Password Guessing

![Détection bruteforce SSH](docs/screenshots/bruteforce-detection.png)

### 2. File Integrity Monitoring (FIM)

Surveillance en temps réel des fichiers critiques du système.
Wazuh détecte toute modification non autorisée sur les fichiers sensibles.

**Fichiers surveillés :**
- `/etc/passwd`, `/etc/shadow`, `/etc/group`
- `/etc/sudoers`, `/etc/hosts`
- `/etc/ssh/sshd_config`
- `/etc/cron.d`, `/bin`, `/usr/bin`

**Test réalisé :** modification de `/etc/hosts` → alerte générée en moins de 30 secondes.

![FIM Detection](docs/screenshots/fim-detection.png)

### 3. Alertes Discord en temps réel

Intégration Wazuh → Discord via script de monitoring qui surveille le fichier
`alerts.json` en temps réel et envoie les alertes automatiquement.

**Fonctionnalités :**
- Alertes colorées selon la sévérité (🟢 Low / 🟡 Medium / 🟠 High / 🔴 Critical)
- Informations détaillées : Agent, Rule ID, Sévérité, Timestamp
- Seuil configurable (MIN_LEVEL)
- Fonctionne avec toutes les règles Wazuh

**Lancement :**
```bash
export DISCORD_WEBHOOK="ton_webhook_url"
docker exec -e DISCORD_WEBHOOK="$DISCORD_WEBHOOK" \
  single-node-wazuh.manager-1 \
  python3 /tmp/wazuh_discord_monitor.py
```

![Alerte Discord temps réel](docs/screenshots/discord-realtime-alert.png)

### 4. Simulation d'attaques avancées

#### Escalade de privilèges (sudo)
Simulation de tentatives d'escalade de privilèges via sudo avec un mauvais mot de passe.
Wazuh a détecté **3 tentatives** via notre règle custom 100202.

- MITRE ATT&CK : T1548.003 — Sudo and Sudo Caching

![Escalade de privilèges](docs/screenshots/tentative_escalade_privileges.png)

#### Scan de ports (nmap)
Simulation d'une reconnaissance réseau avec nmap en mode furtif SYN.
Ports détectés ouverts : 22 (SSH), 80 (HTTP), 443 (HTTPS), 9200 (OpenSearch).
```bash
sudo nmap -sS 127.0.0.1
sudo nmap -A -O 127.0.0.1
```

## 🛠️ Stack technique

- **Wazuh** 4.10.1
- **Docker** & Docker Compose
- **OpenSearch** (Wazuh Indexer)
- **Ubuntu** 22.04

## 📁 Structure du projet

wazuh/
├── docs/
│   ├── installation.md      # Guide d'installation complet
│   ├── architecture.md      # Schéma de l'infrastructure
│   └── screenshots/         # Captures des détections
├── docker/                  # Configuration Docker custom
├── config/                  # Configuration de l'agent
├── rules/                   # Règles de détection custom
├── scripts/                 # Scripts d'automatisation
└── .gitlab-ci.yml           # Pipeline CI/CD

## 📊 Bilan du projet

### Compétences démontrées

| Domaine | Compétences |
|---|---|
| **Cybersécurité** | SIEM, XDR, détection d'intrusions, MITRE ATT&CK |
| **Linux** | Administration système, gestion des services, logs |
| **Docker** | Déploiement de stack multi-conteneurs, volumes, réseaux |
| **Scripting** | Python, Bash, automatisation |
| **DevOps** | CI/CD GitLab, validation automatique, versioning |
| **Réseau** | SSH, ports, scan nmap, protocoles |

### Attaques simulées et détectées

| Attaque | Outil | Règle custom | MITRE ATT&CK |
|---|---|---|---|
| Bruteforce SSH | Hydra | 100100, 100101 | T1110, T1110.001 |
| Bruteforce SSH root | Hydra | 100103 | T1078 |
| Escalade de privilèges | sudo | 100202 | T1548.003 |
| Scan de ports | Nmap | 100200, 100201 | T1046 |
| Modification fichiers | Manuel | Native (550) | T1565 |

### Métriques du projet

| Métrique | Valeur |
|---|---|
| Commits GitLab | 20+ |
| Règles custom créées | 7 |
| Pipeline CI/CD | 3 jobs |
| Services Wazuh déployés | 3 (Manager, Indexer, Dashboard) |
| Version stable | v1.0.0 |
| Alertes générées | 9 000+ |

## 📌 Pistes d'amélioration

- [ ] Ajout d'une VM cible supplémentaire
- [ ] Tableau de bord personnalisé
- [ ] Intégration alertes email
- [ ] Investigation complète d'une alerte documentée