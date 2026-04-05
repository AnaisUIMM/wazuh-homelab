# Guide d'installation — Wazuh Homelab

## Prérequis

- OS : Ubuntu 22.04 / Debian 12
- RAM : 8 Go minimum
- CPU : 4 cœurs minimum
- Disque : 15 Go libres minimum
- Docker >= 24.0
- Docker Compose >= 2.0

## 1. Cloner le dépôt
```bash
git clone git@gitlab.com:anaxis-group/wazuh.git
cd wazuh
```

## 2. Télécharger la configuration Wazuh Docker
```bash
git clone https://github.com/wazuh/wazuh-docker.git -b v4.10.1 --depth=1
cd wazuh-docker/single-node
```

## 3. Générer les certificats SSL
```bash
docker compose -f generate-indexer-certs.yml run --rm generator
```

## 4. Lancer la stack Wazuh
```bash
docker compose up -d
```

Attendre 3 à 5 minutes que tous les services démarrent.

## 5. Accéder au dashboard

- URL : https://localhost
- Login : `admin`
- Mot de passe : `SecretPassword`

> ⚠️ Accepter l'alerte de certificat auto-signé dans le navigateur.

## 6. Installer l'agent sur la machine locale

Depuis le dashboard Wazuh :

1. Cliquer sur **Deploy new agent**
2. Sélectionner **DEB amd64**
3. Server address : `172.22.0.3`
4. Nom de l'agent : `Agent-Wazuh`
5. Copier et exécuter les commandes générées

Vérifier que l'agent est actif :
```bash
docker exec single-node-wazuh.manager-1 /var/ossec/bin/agent_control -l
```

Résultat attendu :

D: 001, Name: Agent-Wazuh, IP: any, Active

## Commandes utiles

| Commande | Description |
|---|---|
| `docker compose up -d` | Démarrer Wazuh |
| `docker compose down` | Arrêter Wazuh |
| `docker compose ps` | Vérifier l'état des conteneurs |
| `docker compose logs -f` | Voir les logs en temps réel |