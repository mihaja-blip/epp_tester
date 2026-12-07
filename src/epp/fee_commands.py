"""
Constructeurs de commandes EPP avec extension Fee (RFC 8748).

Namespace NIC-MG : urn:ietf:params:xml:ns:epp:fee-1.0

Format de requête NIC-MG (structure plate, pas de fee:domain) :
  <fee:check>
    <fee:currency>MGA</fee:currency>
    <fee:command name="create"><fee:period unit="y">1</fee:period></fee:command>
    <fee:command name="renew"/>
    <fee:command name="transfer"/>
    <fee:command name="restore"/>
  </fee:check>
"""

from typing import Optional
from lxml import etree

from src.epp.commands import EPP_NS, _new_cltr_id, _to_xml_str

DOMAIN_NS = "urn:ietf:params:xml:ns:domain-1.0"

# Namespace fee NIC-MG (variante avec epp: dans le chemin)
FEE_NS = "urn:ietf:params:xml:ns:epp:fee-1.0"

# Commandes tarifées par défaut (toutes celles retournées par NIC-MG)
FEE_DEFAULT_COMMANDS = ("create", "renew", "transfer", "restore")

_NSMAP = {None: EPP_NS, "domain": DOMAIN_NS, "fee": FEE_NS}


def D(tag: str) -> str:
    return f"{{{DOMAIN_NS}}}{tag}"


def F(tag: str) -> str:
    return f"{{{FEE_NS}}}{tag}"


def build_domain_check_with_fee(
    names: list[str],
    currency: str = "MGA",
    period: int = 1,
    period_unit: str = "y",
    commands: Optional[list[str]] = None,
) -> str:
    """Construit domain:check avec l'extension fee:check (format NIC-MG).

    Structure de l'extension (plate, sans fee:domain) :
        <fee:check>
          <fee:currency>MGA</fee:currency>
          <fee:command name="create"><fee:period unit="y">1</fee:period></fee:command>
          <fee:command name="renew"/>
          <fee:command name="transfer"/>
          <fee:command name="restore"/>
        </fee:check>

    Args:
        names: liste de noms de domaine à vérifier (ex: ["example.mg"])
        currency: devise ISO 4217 (ex: "MGA", "USD", "EUR")
        period: durée pour la commande create
        period_unit: unité de la période — "y" (années) ou "m" (mois)
        commands: liste des commandes à interroger ; si None → les 4 défauts

    Returns:
        Chaîne XML de la commande domain:check+fee.
    """
    if not names:
        raise ValueError("Au moins un nom de domaine est requis")
    if commands is None:
        commands = list(FEE_DEFAULT_COMMANDS)

    root = etree.Element("epp", nsmap=_NSMAP)
    command_el = etree.SubElement(root, "command")

    # Corps : domain:check standard
    check = etree.SubElement(command_el, "check")
    domain_check = etree.SubElement(check, D("check"))
    for name in names:
        etree.SubElement(domain_check, D("name")).text = name

    # Extension : fee:check (structure plate NIC-MG)
    extension = etree.SubElement(command_el, "extension")
    fee_check = etree.SubElement(extension, F("check"))

    etree.SubElement(fee_check, F("currency")).text = currency

    for cmd_name in commands:
        fee_cmd = etree.SubElement(fee_check, F("command"))
        fee_cmd.set("name", cmd_name)
        # Seul create porte une période dans le format NIC-MG
        if cmd_name == "create":
            fee_period = etree.SubElement(fee_cmd, F("period"))
            fee_period.set("unit", period_unit)
            fee_period.text = str(period)

    etree.SubElement(command_el, "clTRID").text = _new_cltr_id()
    return _to_xml_str(root)
