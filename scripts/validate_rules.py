#!/usr/bin/env python3
"""
Script de validation des règles Wazuh custom
Vérifie la syntaxe XML et les contraintes Wazuh
"""

import xml.etree.ElementTree as ET
import sys
import os

def validate_rules(filepath):
    errors = []
    warnings = []

    # Vérifier que le fichier existe
    if not os.path.exists(filepath):
        print(f"❌ Fichier introuvable : {filepath}")
        return False

    # Vérifier la syntaxe XML
    try:
        tree = ET.parse(filepath)
        root = tree.getroot()
        print(f"✅ Syntaxe XML valide : {filepath}")
    except ET.ParseError as e:
        print(f"❌ Erreur XML : {e}")
        return False

    # Vérifier la structure
    if root.tag != "group":
        errors.append(f"❌ Balise racine invalide : '{root.tag}' (attendu: 'group')")

    # Vérifier chaque règle
    rules = root.findall("rule")
    if not rules:
        errors.append("❌ Aucune règle trouvée dans le fichier")

    ids = []
    for rule in rules:
        rule_id = rule.get("id")
        level = rule.get("level")
        description = rule.find("description")

        # Vérifier l'ID
        if not rule_id:
            errors.append("❌ Règle sans ID trouvée")
        else:
            # Vérifier que l'ID est dans la plage custom (100000+)
            if int(rule_id) < 100000:
                warnings.append(f"⚠️  Règle {rule_id} : ID inférieur à 100000 (risque de conflit)")
            # Vérifier les doublons
            if rule_id in ids:
                errors.append(f"❌ Règle {rule_id} : ID dupliqué")
            ids.append(rule_id)

        # Vérifier le niveau
        if not level:
            errors.append(f"❌ Règle {rule_id} : niveau manquant")
        elif not 0 <= int(level) <= 15:
            errors.append(f"❌ Règle {rule_id} : niveau {level} invalide (0-15)")

        # Vérifier la description
        if description is None or not description.text:
            errors.append(f"❌ Règle {rule_id} : description manquante")
        else:
            print(f"  ✅ Règle {rule_id} (level {level}) : {description.text}")

    # Afficher les warnings
    for w in warnings:
        print(w)

    # Afficher les erreurs
    for e in errors:
        print(e)

    if errors:
        print(f"\n❌ Validation échouée : {len(errors)} erreur(s) trouvée(s)")
        return False

    print(f"\n✅ Validation réussie : {len(rules)} règle(s) valide(s)")
    return True

if __name__ == "__main__":
    filepath = sys.argv[1] if len(sys.argv) > 1 else "rules/custom_rules.xml"
    success = validate_rules(filepath)
    sys.exit(0 if success else 1)