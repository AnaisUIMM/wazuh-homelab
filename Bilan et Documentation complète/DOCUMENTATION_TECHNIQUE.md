````markdown
# 📋 Documentation Technique — Wazuh Homelab

**Auteur :** Anaïs Leclerc  
**Date :** Avril 2026  
**Version :** 1.0.0  

---

## 1. Contexte et objectifs

Ce document est une documentation technique exhaustive du déploiement d'une plateforme SIEM/XDR Wazuh en environnement local. Il détaille chaque choix technique, les problèmes rencontrés et les solutions apportées.

**Pourquoi Wazuh ?**
- Open source et gratuit
- Couvre les cas d'usage SOC : détection, FIM, conformité, réponse aux incidents
- Supporte le framework MITRE ATT&CK nativement
- Communauté active et documentation riche

**Pourquoi Docker ?**
- Reproductibilité totale de l'environnement
- Isolation des composants
- Déploiement rapide sans impact sur le système hôte
- Facilité de remise à zéro en cas de problème

---

## 2. Architecture détaillée

### 2.1 Topologie réseau Docker

```
┌─────────────────────────────────────────────────────┐
│              Docker Network: single-node_default     │
│                    172.22.0.0/16                     │
│                                                      │
│  ┌──────────────────┐    ┌──────────────────────┐   │
│  │  wazuh.manager   │    │   wazuh.indexer      │   │
│  │  172.22.0.3      │───▶│   172.22.0.2         │   │
│  │  Port 1514/1515  │    │   Port 9200          │   │
│  │  Port 55000      │    └──────────────────────┘   │
│  └────────┬─────────┘              │                 │
│           │                        │                 │
│           │              ┌─────────▼──────────┐     │
│           │              │  wazuh.dashboard   │     │
│           │              │  Port 443/5601     │     │
│           │              └────────────────────┘     │
└───────────┼─────────────────────────────────────────┘
            │
            │ Port 1514 (TCP)
            │
┌───────────▼─────────────┐
│   Machine hôte           │
│   Agent Wazuh            │
│   172.22.0.1             │
└──────────────────────────┘
```

### 2.2 Flux de données

```
Agent (machine hôte)
    │
    │ Collecte logs : /var/log/auth.log, journald
    │
    ▼
Wazuh Manager (172.22.0.3:1514)
    │
    │ Analyse et corrélation des règles
    │
    ▼
Wazuh Indexer (OpenSearch :9200)
    │
    │ Indexation et stockage
    │
    ▼
Wazuh Dashboard (:443)
    │
    │ Visualisation
    ▼
Analyste SOC
```

---

## 3. Déploiement technique

### 3.1 Génération des certificats SSL

Wazuh utilise mTLS (mutual TLS) pour sécuriser les communications entre ses composants. Le générateur crée :

- **root-ca.pem** → Autorité de certification racine
- **admin.pem / admin-key.pem** → Certificats administrateur OpenSearch
- **wazuh.indexer.pem** → Certificat du nœud indexer
- **wazuh.dashboard.pem** → Certificat du dashboard
- **filebeat.pem** → Certificat Filebeat (utilisé par le manager)

```bash
docker compose -f generate-indexer-certs.yml run --rm generator
```

### 3.2 Variables d'environnement Docker

Le fichier `docker-compose.yml` définit les variables critiques :

```yaml
OPENSEARCH_JAVA_OPTS: "-Xms1g -Xmx1g"  # Mémoire heap Java
INDEXER_URL: "https://wazuh.indexer:9200"
WAZUH_API_URL: "https://wazuh.manager"
```

**Choix technique :** La mémoire heap Java est limitée à 1 Go pour s'adapter aux contraintes de la machine (7.6 Go de RAM totale avec 3 conteneurs).

### 3.3 Vérification de l'état des services

```bash
docker exec single-node-wazuh.manager-1 /var/ossec/bin/wazuh-control status
```

Services critiques et leur rôle :

| Service | Rôle |
|---|---|
| wazuh-analysisd | Moteur d'analyse des règles |
| wazuh-remoted | Communication avec les agents |
| wazuh-syscheckd | File Integrity Monitoring |
| wazuh-logcollector | Collecte des logs locaux |
| wazuh-db | Base de données SQLite interne |
| wazuh-integratord | Intégrations externes (Discord, Slack) |
| wazuh-authd | Authentification des agents |
| wazuh-apid | API REST Wazuh |

---

## 4. Configuration de l'agent

### 4.1 Sources de logs configurées

```xml
<!-- Logs système via journald (systemd) -->
<localfile>
  <log_format>journald</log_format>
  <location>journald</location>
</localfile>

<!-- Logs d'authentification SSH -->
<localfile>
  <log_format>syslog</log_format>
  <location>/var/log/auth.log</location>
</localfile>

<!-- Logs système général -->
<localfile>
  <log_format>syslog</log_format>
  <location>/var/log/syslog</location>
</localfile>
```

**Pourquoi deux sources pour les logs SSH ?**
Sur Ubuntu 22.04, les logs SSH sont disponibles à la fois dans `journald` et dans `/var/log/auth.log`. La double configuration garantit qu'aucune alerte n'est manquée, même si l'une des sources est temporairement indisponible.

### 4.2 Configuration syscollector

```xml
<wodle name="syscollector">
  <disabled>no</disabled>
  <interval>1h</interval>
  <hardware>yes</hardware>
  <os>yes</os>
  <network>yes</network>
  <packages>yes</packages>
  <ports all="no">yes</ports>
  <processes>yes</processes>
</wodle>
```

Syscollector collecte toutes les heures l'inventaire complet de la machine : hardware, OS, paquets installés, ports ouverts, processus actifs. Ces données alimentent le module de détection de vulnérabilités.

---

## 5. File Integrity Monitoring — Analyse technique

### 5.1 Fonctionnement interne

Wazuh FIM utilise deux mécanismes complémentaires :

- **Scan périodique** (toutes les 300 secondes) : calcul des checksums MD5/SHA1/SHA256 de tous les fichiers surveillés et comparaison avec la baseline
- **Realtime** (inotify) : surveillance des événements filesystem en temps réel via l'API inotify du noyau Linux

```xml
<directories check_all="yes" realtime="yes">/etc/passwd</directories>
```

- `check_all` → vérifie MD5, SHA1, SHA256, permissions, propriétaire, groupe, taille, date
- `realtime` → active inotify pour la détection instantanée

### 5.2 Test et résultat

```bash
sudo sh -c 'echo "# test FIM wazuh" >> /etc/hosts'
```

Alerte générée (Rule 550) :
```
Rule: 550 (level 7) -> 'Integrity checksum changed.'
File: /etc/hosts
Event: modified
```

### 5.3 Limitation identifiée

Le FIM en mode `realtime` consomme un descripteur inotify par répertoire surveillé. Sur des systèmes avec de nombreux fichiers, cela peut atteindre la limite du noyau (`fs.inotify.max_user_watches`). Pour ce lab, la configuration reste dans des limites acceptables.

---

## 6. Règles de détection custom — Analyse technique

### 6.1 Structure d'une règle Wazuh

```xml
<rule id="100103" level="12">
  <if_sid>5758</if_sid>          <!-- Déclenche si la règle parente 5758 matche -->
  <match>root</match>             <!-- Filtre sur le contenu du log -->
  <description>Tentative de bruteforce SSH sur le compte root</description>
  <mitre>
    <id>T1078</id>               <!-- Technique MITRE ATT&CK -->
  </mitre>
  <group>authentication_failures,privilege_escalation,</group>
</rule>
```

**Explication des attributs :**
- `id` → identifiant unique (100000+ pour les règles custom)
- `level` → sévérité de 0 à 15 (15 = critique)
- `if_sid` → hérite d'une règle parente (corrélation)
- `frequency` + `timeframe` → détection de fréquence (N événements en X secondes)
- `if_matched_sid` → déclenche si N occurrences de la règle parente

### 6.2 Règles de corrélation temporelle

```xml
<rule id="100100" level="10" frequency="5" timeframe="60">
  <if_matched_sid>5758</if_matched_sid>
  <description>Bruteforce SSH détecté - 5 tentatives en 60 secondes</description>
</rule>
```

Cette règle utilise un **compteur de fréquence** : elle se déclenche uniquement si la règle 5758 (échec SSH) est observée 5 fois en 60 secondes depuis la même source IP. Cela évite les faux positifs sur des erreurs de mot de passe isolées.

### 6.3 Problème rencontré et résolution

**Problème :** La règle 100103 ne se déclenchait pas malgré des tentatives SSH sur root.

**Diagnostic :**
```bash
docker exec single-node-wazuh.manager-1 grep -A3 "5401" /var/ossec/logs/alerts/alerts.log
```

**Cause identifiée :** Ubuntu bloque les connexions SSH root par défaut (`PermitRootLogin no`), donc le message loggé n'est pas `invalid user root` mais `maximum authentication attempts exceeded for root`. Le SID parent utilisé (5760) ne correspondait pas au bon décodeur.

**Solution :** Utilisation du SID 5758 (`Maximum authentication attempts exceeded`) qui correspond au message réel dans les logs.

### 6.4 Validation du pipeline CI/CD

Le script `scripts/validate_rules.py` vérifie automatiquement :

- Syntaxe XML valide
- IDs dans la plage custom (100000+)
- Absence de doublons
- Présence obligatoire d'une description
- Niveau entre 0 et 15

```bash
python3 scripts/validate_rules.py rules/custom_rules.xml
# ✅ Syntaxe XML valide : rules/custom_rules.xml
# ✅ Règle 100100 (level 10) : Bruteforce SSH détecté...
# ✅ Validation réussie : 7 règle(s) valide(s)
```

---

## 7. Simulation d'attaques — Analyse technique

### 7.1 Bruteforce SSH avec Hydra

```bash
hydra -l root -P rockyou.txt ssh://127.0.0.1 -t 4 -I
```

**Paramètres :**
- `-l root` → utilisateur cible
- `-P rockyou.txt` → dictionnaire de mots de passe (10M entrées)
- `-t 4` → 4 threads parallèles
- `-I` → ignore le fichier de restauration précédent

**Comportement observé :**
SSH limite à 6 tentatives par connexion (`MaxAuthTries 6` par défaut). Hydra ouvre plusieurs connexions simultanées pour contourner cette limite, générant des logs `maximum authentication attempts exceeded`.

**Détection :**
- Rule 5758 → chaque tentative échouée
- Rule 100103 → bruteforce sur root détecté
- Rule 100101 → seuil critique atteint (20+ tentatives/60s)

### 7.2 Escalade de privilèges sudo

```bash
for i in {1..5}; do sudo -k && echo "wrongpassword" | sudo -S whoami 2>&1; done
```

**Mécanisme :**
- `sudo -k` → invalide le cache sudo (force la demande de mot de passe)
- `echo "wrongpassword" | sudo -S` → pipe le mauvais mot de passe vers sudo via stdin
- `-S` → lit le mot de passe depuis stdin

**Log généré :**
```
sudo: leclerc : 1 incorrect password attempt ; TTY=pts/1 ; 
PWD=/home/leclerc ; USER=root ; COMMAND=/usr/bin/whoami
```

**Détection :** Rule 100202 (frequency=3, timeframe=60) → se déclenche après 3 échecs en 60 secondes.

### 7.3 Scan de ports Nmap

```bash
sudo nmap -sS 127.0.0.1    # Scan SYN furtif
sudo nmap -A -O 127.0.0.1  # Scan agressif avec détection OS
```

**Scan SYN (-sS) :**
Envoie des paquets SYN sans compléter le handshake TCP. Les ports ouverts répondent SYN-ACK, les ports fermés répondent RST. Nmap envoie ensuite RST pour ne pas établir de connexion complète. Considéré comme "furtif" car certains IDS basiques ne logguent que les connexions complètes.

**Ports détectés :**

| Port | Service | Commentaire |
|---|---|---|
| 22/tcp | SSH | Service SSH de la machine |
| 80/tcp | HTTP | Service web |
| 443/tcp | HTTPS | Wazuh Dashboard |
| 631/tcp | IPP | CUPS (impression) |
| 9200/tcp | OpenSearch | Wazuh Indexer |

---

## 8. Intégration Discord — Analyse technique

### 8.1 Architecture du monitoring

Le script `wazuh_discord_monitor.py` utilise le mécanisme `tail -f` en Python :

```python
with open(ALERTS_FILE, "r") as f:
    f.seek(0, 2)  # Aller à la fin du fichier (SEEK_END)
    while True:
        line = f.readline()
        if not line:
            time.sleep(1)  # Polling toutes les secondes
            continue
        alert = json.loads(line.strip())
        if int(alert["rule"]["level"]) >= MIN_LEVEL:
            send_discord(alert)
```

**Pourquoi cette approche ?**
L'API native d'intégration Wazuh nécessite de modifier `ossec.conf` du manager, ce qui sur Docker cause des problèmes de persistence. Le script externe lit directement `alerts.json` qui est un fichier append-only — chaque nouvelle alerte est une nouvelle ligne JSON.

### 8.2 Format des alertes Discord

Les alertes utilisent l'API Discord Embeds avec un code couleur selon la sévérité :

```python
LEVEL_COLORS = {
    "low":      3066993,   # Vert  (#2ECC71)
    "medium":   16776960,  # Jaune (#FFFF00)
    "high":     15105570,  # Orange (#E67E22)
    "critical": 15158332,  # Rouge (#E74C3C)
}
```

### 8.3 Problème rencontré et résolution

**Problème :** Les URLs de webhook Discord postées dans un chat public sont automatiquement révoquées par Discord (détection par leurs systèmes de sécurité).

**Solution :** Stockage du webhook dans un fichier `.env` local ajouté au `.gitignore` :

```bash
echo 'DISCORD_WEBHOOK=https://discord.com/api/webhooks/...' > .env
echo '.env' >> .gitignore
```

Chargement via :
```bash
source .env && export DISCORD_WEBHOOK
```

---

## 9. Pipeline CI/CD GitLab — Analyse technique

### 9.1 Structure du pipeline

```yaml
stages:
  - validate    # Validation syntaxe et structure
  - quality     # Vérification qualité documentation
```

**Choix du séquencement :** Le stage `validate` bloque le stage `quality` en cas d'échec. Si les règles XML sont invalides, inutile de vérifier la documentation.

### 9.2 Jobs en détail

**validate-rules :**
```yaml
validate-rules:
  stage: validate
  image: python:3.11-alpine
  script:
    - python3 scripts/validate_rules.py rules/custom_rules.xml
```

Utilise `python:3.11-alpine` (image légère ~50 Mo) plutôt que `python:3.11` (~900 Mo) pour réduire le temps de pull.

**validate-structure :**
```yaml
validate-structure:
  stage: validate
  image: alpine:latest
  script:
    - for dir in docs docker config rules scripts; do
        [ -d "$dir" ] && echo "✅ $dir" || exit 1
      done
```

Vérifie que tous les dossiers obligatoires existent — évite les commits incomplets.

**validate-docs :**
```yaml
validate-docs:
  stage: quality
  script:
    - [ $(wc -l < README.md) -gt 20 ] && echo "✅ README OK" || exit 1
```

Vérifie un minimum de contenu dans la documentation.

### 9.3 Problème rencontré et résolution

**Problème :** Le fichier `custom_rules.xml` avec deux groupes XML séparés causait l'erreur `junk after document element: line 51`.

**Cause :** XML n'accepte qu'un seul élément racine. Deux balises `<group>` au même niveau sont invalides.

**Solution :** Fusion en un seul groupe avec plusieurs noms :
```xml
<group name="custom_ssh,custom_recon,">
  <!-- toutes les règles -->
</group>
```

---

## 10. Sécurité du projet

### 10.1 Données sensibles

| Donnée | Traitement |
|---|---|
| Webhook Discord | Stocké dans `.env` (gitignore) |
| Mot de passe Wazuh | Mot de passe par défaut public (SecretPassword) |
| Clé SSH privée | Jamais committée, stockée localement |
| Clé de cluster Wazuh | Valeur par défaut de l'image Docker |

### 10.2 Vérification avant publication GitHub

```bash
git ls-files | xargs grep -n "discord.com/api/webhooks\|password\|token" 2>/dev/null
# Résultat : docs/installation.md:40:- Mot de passe : SecretPassword
# → Mot de passe par défaut public, non sensible
```

---

## 11. Métriques finales

| Métrique | Valeur |
|---|---|
| Commits GitLab | 20+ |
| Règles custom MITRE ATT&CK | 7 |
| Jobs CI/CD | 3 |
| Services Wazuh | 3 (Manager, Indexer, Dashboard) |
| Version stable taguée | v1.0.0 |
| Alertes générées | 9 000+ |
| Problèmes rencontrés et résolus | 8 |

---

## 12. Retour d'expérience (RETEX)

### Ce qui a bien fonctionné

- Le déploiement Docker via `docker compose` est rapide et reproductible — l'ensemble de la stack démarre en 5 minutes
- Le système de règles Wazuh est très flexible — la corrélation temporelle (frequency/timeframe) permet de réduire drastiquement les faux positifs
- Le pipeline CI/CD détecte immédiatement les erreurs de syntaxe XML avant déploiement en production

### Difficultés techniques majeures

**1. Corruption du fichier ossec.conf**
La modification de `ossec.conf` via `docker cp` avec un fichier incomplet (deux balises racines XML) a cassé le manager plusieurs fois. Les volumes Docker persistent la configuration même après `docker compose down`. Solution définitive : utiliser `sed` directement dans le conteneur ou `docker compose down -v` pour repartir d'une base propre.

**2. Révocation automatique des webhooks Discord**
Discord détecte et révoque automatiquement les URLs de webhook exposées dans des chats publics. Solution : ne jamais copier une URL de webhook dans un chat — toujours l'injecter directement via variable d'environnement dans le terminal.

**3. Identification du bon SID parent**
Les règles Wazuh s'appuient sur des SIDs parents qui varient selon la version et la configuration. La bonne pratique est de toujours vérifier les logs réels (`alerts.log`) avant d'écrire une règle de corrélation, plutôt que de se fier à la documentation.

### Leçons apprises

- Toujours valider une configuration XML avant de la copier dans un conteneur en production
- Les volumes Docker persistent les données — un `docker compose down -v` est parfois nécessaire pour repartir proprement
- Les règles de sécurité Discord (révocation automatique des webhooks) s'appliquent même aux chats privés — utiliser des variables d'environnement systématiquement

---

*Documentation technique rédigée dans le cadre d'un projet personnel de cybersécurité — Avril 2026*
````