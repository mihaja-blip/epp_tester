"""
Constructeurs de commandes XML EPP pour l'extension Grace Period (RFC 3915).

RFC 3915 définit des périodes de grâce après certaines opérations sur les domaines,
ainsi que les commandes de restauration (restore) pour les domaines supprimés
pendant leur période de rédemption.

Namespace : urn:ietf:params:xml:ns:rgp-1.0

Périodes de grâce (§ 3.1) :
  addGracePeriod        — 5 j après domain:create
  renewGracePeriod      — 5 j après domain:renew
  autoRenewGracePeriod  — 45 j après renouvellement automatique
  transferGracePeriod   — 5 j après domain:transfer
  redemptionGracePeriod — 30 j après domain:delete (restauration possible)
  pendingRestore        — 7 j après restore:request (rapport requis)
  pendingDelete         — 5 j après fin de rédemption (suppression définitive imminente)
"""

from typing import Optional
from lxml import etree

from src.epp.commands import EPP_NS, _new_cltr_id, _to_xml_str

# Namespace RGP (RFC 3915)
RGP_NS = "urn:ietf:params:xml:ns:rgp-1.0"

# Namespace domaine — requis car restore s'appuie sur domain:update
DOMAIN_NS = "urn:ietf:params:xml:ns:domain-1.0"

# Map des namespaces pour les commandes RGP
_NSMAP = {None: EPP_NS, "domain": DOMAIN_NS, "rgp": RGP_NS}

# Les 7 statuts RGP définis par la RFC 3915 § 3.1
RGP_STATUSES = (
    "addGracePeriod",
    "autoRenewGracePeriod",
    "renewGracePeriod",
    "transferGracePeriod",
    "redemptionGracePeriod",
    "pendingRestore",
    "pendingDelete",
)

# Couleurs d'affichage par statut (utilisées par l'UI)
RGP_STATUS_COLORS: dict[str, str] = {
    "addGracePeriod":        "#4caf50",   # vert
    "renewGracePeriod":      "#03a9f4",   # bleu clair
    "autoRenewGracePeriod":  "#2196f3",   # bleu
    "transferGracePeriod":   "#9c27b0",   # violet
    "redemptionGracePeriod": "#ff9800",   # orange
    "pendingRestore":        "#ff5722",   # orange foncé
    "pendingDelete":         "#f44336",   # rouge
}

# URI de l'extension à déclarer dans <login> (RFC 3915 § 3.3)
RGP_EXT_URI = RGP_NS


def _epp_root() -> etree._Element:
    """Crée l'élément racine <epp> avec les namespaces EPP, domain et RGP."""
    return etree.Element("epp", nsmap=_NSMAP)


def D(tag: str) -> str:
    """Clark notation pour le namespace domain."""
    return f"{{{DOMAIN_NS}}}{tag}"


def R(tag: str) -> str:
    """Clark notation pour le namespace RGP."""
    return f"{{{RGP_NS}}}{tag}"


# ---------------------------------------------------------------------------
# domain:update + rgp:update op="request" — Demande de restauration
# RFC 3915 § 3.2.3
# ---------------------------------------------------------------------------

def build_domain_restore_request(name: str) -> str:
    """Construit une demande de restauration EPP (restore:request).

    Envoyée par le registrar pendant la redemptionGracePeriod (30 jours après
    domain:delete) pour demander la restauration du domaine supprimé.
    Le serveur passe le domaine en état pendingRestore.

    Le registrar doit ensuite envoyer un restore:report dans les 7 jours
    (pendant la période pendingRestore).

    Args:
        name: nom de domaine à restaurer (ex: "example.mg")

    Returns:
        Chaîne XML de la commande domain:update + extension rgp:update op="request".
    """
    root = _epp_root()
    command = etree.SubElement(root, "command")

    # domain:update requis comme corps de commande (RFC 3915 § 3.2.3)
    update = etree.SubElement(command, "update")
    domain_update = etree.SubElement(update, D("update"))
    etree.SubElement(domain_update, D("name")).text = name
    # <domain:chg/> vide requis par le schéma domain XSD
    etree.SubElement(domain_update, D("chg"))

    # Extension RGP — restore request
    extension = etree.SubElement(command, "extension")
    rgp_update = etree.SubElement(extension, R("update"))
    restore = etree.SubElement(rgp_update, R("restore"))
    restore.set("op", "request")

    cl_trid = etree.SubElement(command, "clTRID")
    cl_trid.text = _new_cltr_id()
    return _to_xml_str(root)


# ---------------------------------------------------------------------------
# domain:update + rgp:update op="report" — Rapport de restauration
# RFC 3915 § 3.2.3
# ---------------------------------------------------------------------------

def build_domain_restore_report(
    name: str,
    pre_data: str,
    post_data: str,
    del_time: str,
    rest_time: str,
    rest_reason: str,
    statement1: str,
    statement2: str,
    other: Optional[str] = None,
) -> str:
    """Construit un rapport de restauration EPP (restore:report).

    Envoyé par le registrar pendant la période pendingRestore (7 jours)
    pour justifier la restauration du domaine. Obligatoire selon RFC 3915.

    Args:
        name: nom de domaine à restaurer
        pre_data: données WHOIS telles qu'elles existaient avant la suppression
                  (snapshot du domaine au moment du delete)
        post_data: données WHOIS telles qu'elles seront après restauration
                   (peut différer de pre_data si des modifications sont prévues)
        del_time: date/heure de suppression initiale au format ISO 8601
                  (ex: "2024-01-10T22:00:00.0Z")
        rest_time: date/heure de la demande de restauration au format ISO 8601
                   (ex: "2024-02-05T14:30:00.0Z")
        rest_reason: motif de la restauration (texte libre, ex: "Registrant error")
        statement1: première déclaration obligatoire RFC 3915 § 3.2.3 —
                    déclaration que le registrar restaure le domaine pour le
                    détenteur légitime et non pour s'approprier le nom
        statement2: deuxième déclaration obligatoire RFC 3915 § 3.2.3 —
                    déclaration que les informations du rapport sont exactes
        other: informations complémentaires optionnelles

    Returns:
        Chaîne XML de la commande domain:update + extension rgp:update op="report".
    """
    root = _epp_root()
    command = etree.SubElement(root, "command")

    # domain:update requis comme corps de commande
    update = etree.SubElement(command, "update")
    domain_update = etree.SubElement(update, D("update"))
    etree.SubElement(domain_update, D("name")).text = name
    etree.SubElement(domain_update, D("chg"))

    # Extension RGP — restore report
    extension = etree.SubElement(command, "extension")
    rgp_update = etree.SubElement(extension, R("update"))
    restore = etree.SubElement(rgp_update, R("restore"))
    restore.set("op", "report")

    report = etree.SubElement(restore, R("report"))

    etree.SubElement(report, R("preData")).text = pre_data
    etree.SubElement(report, R("postData")).text = post_data
    etree.SubElement(report, R("delTime")).text = del_time
    etree.SubElement(report, R("restTime")).text = rest_time
    etree.SubElement(report, R("restReason")).text = rest_reason
    etree.SubElement(report, R("statement")).text = statement1
    etree.SubElement(report, R("statement")).text = statement2

    if other:
        etree.SubElement(report, R("other")).text = other

    cl_trid = etree.SubElement(command, "clTRID")
    cl_trid.text = _new_cltr_id()
    return _to_xml_str(root)
