"""
Parseur de réponses EPP (RFC 5730 + extension RFC 3915).

Extrait le code retour, le message, les données métier et
les extensions (notamment les statuts RGP RFC 3915) d'une réponse XML EPP.
"""

from dataclasses import dataclass, field
from lxml import etree

# Namespace EPP — utilisé pour toutes les recherches XPath
EPP_NS = "urn:ietf:params:xml:ns:epp-1.0"
_NS = {"epp": EPP_NS}

# Namespace RGP (RFC 3915) — pour l'extraction des statuts de période de grâce
RGP_NS = "urn:ietf:params:xml:ns:rgp-1.0"

# Namespace Fee (RFC 8748 / NIC-MG) — tarification EPP
FEE_NS = "urn:ietf:params:xml:ns:epp:fee-1.0"


@dataclass
class EppResponse:
    """Représentation structurée d'une réponse EPP.

    Attributes:
        code: code retour numérique EPP (ex: 1000, 2303)
        message: texte du message de résultat
        raw_xml: trame XML brute reçue du serveur
        data: données métier extraites (resData, msgQ, svID…)
    """

    code: int
    message: str
    raw_xml: str
    data: dict = field(default_factory=dict)

    def is_success(self) -> bool:
        """Retourne True si la réponse indique un succès (code 1xxx)."""
        return 1000 <= self.code < 2000

    def is_error(self) -> bool:
        """Retourne True si la réponse indique une erreur (code 2xxx)."""
        return self.code >= 2000

    def __str__(self) -> str:
        status = "OK" if self.is_success() else "ERR"
        return f"EppResponse[{status} {self.code}] {self.message}"


def parse(xml_str: str) -> EppResponse:
    """Parse une réponse XML EPP et retourne un EppResponse.

    Extrait :
    - <result code="..."> : code retour numérique
    - <msg> : texte du message
    - <msgQ> : informations sur la file de messages (si présente)
    - <svTRID> : identifiant transaction serveur (si présent)
    - <resData> : données métier de la réponse (si présentes)

    Args:
        xml_str: chaîne XML brute reçue du serveur EPP

    Returns:
        EppResponse parsée

    Raises:
        ValueError: si le XML est invalide ou manque de structure EPP
    """
    if not xml_str or not xml_str.strip():
        raise ValueError("Réponse XML EPP vide")

    try:
        root = etree.fromstring(xml_str.encode("utf-8"))
    except etree.XMLSyntaxError as exc:
        raise ValueError(f"XML EPP invalide : {exc}") from exc

    # Cherche l'élément <response> — peut être direct ou imbriqué dans <epp>
    response_el = root.find("epp:response", _NS)
    if response_el is None:
        # Certains serveurs retournent <response> à la racine sans <epp>
        if root.tag == f"{{{EPP_NS}}}response":
            response_el = root
        else:
            # Peut-être un greeting (<greeting>) — retourner code 1000 par convention
            greeting_el = root.find("epp:greeting", _NS)
            if greeting_el is not None:
                sv_id = _extract_text(greeting_el, "epp:svID", _NS) or "unknown"
                # Extrait les objURI et extURI annoncés dans le svcMenu
                svc_menu = greeting_el.find("epp:svcMenu", _NS)
                obj_uris: list[str] = []
                ext_uris: list[str] = []
                if svc_menu is not None:
                    obj_uris = [
                        el.text.strip()
                        for el in svc_menu.findall("epp:objURI", _NS)
                        if el.text
                    ]
                    svc_ext = svc_menu.find("epp:svcExtension", _NS)
                    if svc_ext is not None:
                        ext_uris = [
                            el.text.strip()
                            for el in svc_ext.findall("epp:extURI", _NS)
                            if el.text
                        ]
                return EppResponse(
                    code=1000,
                    message="Greeting reçu",
                    raw_xml=xml_str,
                    data={
                        "svID": sv_id,
                        "type": "greeting",
                        "objURIs": obj_uris,
                        "extURIs": ext_uris,
                    },
                )
            raise ValueError("Réponse EPP sans élément <response> ni <greeting>")

    # Extraction du code et message depuis <result code="..."><msg>
    result_el = response_el.find("epp:result", _NS)
    if result_el is None:
        raise ValueError("Réponse EPP sans élément <result>")

    code_str = result_el.get("code", "0")
    try:
        code = int(code_str)
    except ValueError:
        raise ValueError(f"Code retour EPP invalide : {code_str!r}")

    msg_el = result_el.find("epp:msg", _NS)
    message = msg_el.text.strip() if msg_el is not None and msg_el.text else ""

    # Extraction des données supplémentaires
    data: dict = {}

    # <svTRID> : identifiant transaction serveur
    sv_trid = _extract_text(response_el, "epp:trID/epp:svTRID", _NS)
    if sv_trid:
        data["svTRID"] = sv_trid

    # <clTRID> : identifiant transaction client
    cl_trid = _extract_text(response_el, "epp:trID/epp:clTRID", _NS)
    if cl_trid:
        data["clTRID"] = cl_trid

    # <msgQ> : file de messages (présente dans les réponses poll 1301)
    msg_q_el = response_el.find("epp:msgQ", _NS)
    if msg_q_el is not None:
        data["msgQ"] = {
            "count": msg_q_el.get("count"),
            "id": msg_q_el.get("id"),
        }
        # Message de la file
        q_msg_el = msg_q_el.find("epp:msg", _NS)
        if q_msg_el is not None and q_msg_el.text:
            data["msgQ"]["msg"] = q_msg_el.text.strip()

    # <resData> : données métier (check, info, create…)
    res_data_el = response_el.find("epp:resData", _NS)
    if res_data_el is not None:
        # Sérialise resData pour l'exploiter ultérieurement
        data["resData"] = etree.tostring(res_data_el, encoding="unicode")

    # <extValue> : valeurs d'erreur étendues
    ext_values = []
    for ext_val in result_el.findall("epp:extValue", _NS):
        reason_el = ext_val.find("epp:reason", _NS)
        value_el = ext_val.find("epp:value", _NS)
        ext_values.append({
            "reason": reason_el.text.strip() if reason_el is not None and reason_el.text else "",
            "value": etree.tostring(value_el, encoding="unicode") if value_el is not None else "",
        })
    if ext_values:
        data["extValue"] = ext_values

    # <extension> : extensions EPP (RFC 3915 RGP, RFC 8748 fee…)
    ext_el = response_el.find("epp:extension", _NS)
    if ext_el is not None:
        data["extension"] = etree.tostring(ext_el, encoding="unicode")
        _parse_rgp_extension(ext_el, data)
        _parse_fee_extension(ext_el, data)

    return EppResponse(code=code, message=message, raw_xml=xml_str, data=data)


def _extract_text(element: etree._Element, xpath: str, ns: dict) -> str | None:
    """Extrait le texte d'un élément via XPath, retourne None si absent."""
    found = element.find(xpath, ns)
    if found is not None and found.text:
        return found.text.strip()
    return None


def _parse_rgp_extension(ext_el: etree._Element, data: dict) -> None:
    """Extrait les statuts RGP RFC 3915 depuis le bloc <extension>.

    Cherche <rgp:infData> dans l'extension et extrait la liste des
    statuts de période de grâce actifs sur le domaine.

    Args:
        ext_el: élément <extension> de la réponse EPP
        data: dict de données à enrichir
    """
    # <rgp:infData> contient les statuts de période de grâce (domain:info)
    rgp_inf = ext_el.find(f"{{{RGP_NS}}}infData")
    if rgp_inf is not None:
        statuses = [
            el.get("s")
            for el in rgp_inf.findall(f"{{{RGP_NS}}}rgpStatus")
            if el.get("s")
        ]
        if statuses:
            data["rgpStatuses"] = statuses

    # <rgp:upData> peut être retourné après un restore:request réussi
    rgp_up = ext_el.find(f"{{{RGP_NS}}}upData")
    if rgp_up is not None:
        rgp_status_el = rgp_up.find(f"{{{RGP_NS}}}rgpStatus")
        if rgp_status_el is not None and rgp_status_el.get("s"):
            data["rgpUpStatus"] = rgp_status_el.get("s")


def _parse_fee_extension(ext_el: etree._Element, data: dict) -> None:
    """Extrait les tarifs fee (RFC 8748 / NIC-MG) depuis le bloc <extension>.

    Cherche <fee:chkData> et extrait pour chaque domaine (fee:cd) :
    - disponibilité (avail), classe tarifaire, et tarif par commande.

    Args:
        ext_el: élément <extension> de la réponse EPP
        data: dict de données à enrichir avec la clé "feeData"
    """
    fee_chk = ext_el.find(f"{{{FEE_NS}}}chkData")
    if fee_chk is None:
        return

    fee_data: dict = {}

    # Devise commune à tous les domaines
    currency_el = fee_chk.find(f"{{{FEE_NS}}}currency")
    if currency_el is not None and currency_el.text:
        fee_data["currency"] = currency_el.text.strip()

    # Un fee:cd par domaine vérifié
    domains = []
    for cd_el in fee_chk.findall(f"{{{FEE_NS}}}cd"):
        domain_info: dict = {
            "avail": cd_el.get("avail") == "1",
        }

        obj_id_el = cd_el.find(f"{{{FEE_NS}}}objID")
        if obj_id_el is not None and obj_id_el.text:
            domain_info["name"] = obj_id_el.text.strip()

        cls_el = cd_el.find(f"{{{FEE_NS}}}class")
        if cls_el is not None and cls_el.text:
            domain_info["class"] = cls_el.text.strip()

        # Tarif par commande (create, renew, transfer, restore…)
        commands: dict = {}
        for cmd_el in cd_el.findall(f"{{{FEE_NS}}}command"):
            cmd_name = cmd_el.get("name", "")
            if not cmd_name:
                continue
            cmd_data: dict = {}
            period_el = cmd_el.find(f"{{{FEE_NS}}}period")
            if period_el is not None and period_el.text:
                cmd_data["period"] = period_el.text.strip()
                cmd_data["period_unit"] = period_el.get("unit", "y")
            fee_el = cmd_el.find(f"{{{FEE_NS}}}fee")
            if fee_el is not None and fee_el.text:
                cmd_data["fee"] = fee_el.text.strip()
            commands[cmd_name] = cmd_data

        domain_info["commands"] = commands
        domains.append(domain_info)

    if domains:
        fee_data["domains"] = domains

    if fee_data:
        data["feeData"] = fee_data
