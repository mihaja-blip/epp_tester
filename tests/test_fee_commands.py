"""Tests de l'extension EPP Fee (RFC 8748 / NIC-MG) — fee_commands et parseur."""

import pytest
from lxml import etree

from src.epp.fee_commands import (
    build_domain_check_with_fee,
    FEE_NS,
    FEE_DEFAULT_COMMANDS,
)
from src.epp.commands import EPP_NS
from src.epp.parser import parse

DOMAIN_NS = "urn:ietf:params:xml:ns:domain-1.0"

NS_MAP = {"epp": EPP_NS, "d": DOMAIN_NS, "fee": FEE_NS}


def px(xml_str: str) -> etree._Element:
    return etree.fromstring(xml_str.encode("utf-8"))


# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

class TestFeeConstants:
    def test_fee_ns_value(self):
        assert FEE_NS == "urn:ietf:params:xml:ns:epp:fee-1.0"

    def test_default_commands_contains_four(self):
        assert set(FEE_DEFAULT_COMMANDS) == {"create", "renew", "transfer", "restore"}


# ---------------------------------------------------------------------------
# build_domain_check_with_fee — structure de la requête
# ---------------------------------------------------------------------------

class TestBuildDomainCheckWithFee:
    def test_is_valid_xml(self):
        assert px(build_domain_check_with_fee(["example.mg"])) is not None

    def test_domain_name_in_check(self):
        root = px(build_domain_check_with_fee(["example.mg"]))
        name_el = root.find("epp:command/epp:check/d:check/d:name", NS_MAP)
        assert name_el is not None
        assert name_el.text == "example.mg"

    def test_multiple_domain_names(self):
        root = px(build_domain_check_with_fee(["a.mg", "b.mg", "c.mg"]))
        names = root.findall("epp:command/epp:check/d:check/d:name", NS_MAP)
        assert len(names) == 3
        assert names[0].text == "a.mg"
        assert names[2].text == "c.mg"

    def test_extension_present(self):
        root = px(build_domain_check_with_fee(["example.mg"]))
        ext = root.find("epp:command/epp:extension", NS_MAP)
        assert ext is not None

    def test_fee_check_in_extension(self):
        root = px(build_domain_check_with_fee(["example.mg"]))
        fee_check = root.find("epp:command/epp:extension/fee:check", NS_MAP)
        assert fee_check is not None

    def test_currency_default_mga(self):
        root = px(build_domain_check_with_fee(["example.mg"]))
        currency = root.find("epp:command/epp:extension/fee:check/fee:currency", NS_MAP)
        assert currency is not None
        assert currency.text == "MGA"

    def test_currency_custom(self):
        root = px(build_domain_check_with_fee(["example.mg"], currency="USD"))
        currency = root.find("epp:command/epp:extension/fee:check/fee:currency", NS_MAP)
        assert currency.text == "USD"

    def test_four_default_commands(self):
        root = px(build_domain_check_with_fee(["example.mg"]))
        commands = root.findall("epp:command/epp:extension/fee:check/fee:command", NS_MAP)
        assert len(commands) == 4
        cmd_names = {c.get("name") for c in commands}
        assert cmd_names == {"create", "renew", "transfer", "restore"}

    def test_create_has_period(self):
        root = px(build_domain_check_with_fee(["example.mg"]))
        commands = root.findall("epp:command/epp:extension/fee:check/fee:command", NS_MAP)
        create_cmd = next(c for c in commands if c.get("name") == "create")
        period = create_cmd.find("fee:period", NS_MAP)
        assert period is not None
        assert period.get("unit") == "y"
        assert period.text == "1"

    def test_renew_has_no_period(self):
        # Format NIC-MG : seul create porte une période
        root = px(build_domain_check_with_fee(["example.mg"]))
        commands = root.findall("epp:command/epp:extension/fee:check/fee:command", NS_MAP)
        renew_cmd = next(c for c in commands if c.get("name") == "renew")
        period = renew_cmd.find("fee:period", NS_MAP)
        assert period is None

    def test_transfer_has_no_period(self):
        root = px(build_domain_check_with_fee(["example.mg"]))
        commands = root.findall("epp:command/epp:extension/fee:check/fee:command", NS_MAP)
        transfer_cmd = next(c for c in commands if c.get("name") == "transfer")
        assert transfer_cmd.find("fee:period", NS_MAP) is None

    def test_custom_period(self):
        root = px(build_domain_check_with_fee(["example.mg"], period=2))
        commands = root.findall("epp:command/epp:extension/fee:check/fee:command", NS_MAP)
        create_cmd = next(c for c in commands if c.get("name") == "create")
        period = create_cmd.find("fee:period", NS_MAP)
        assert period.text == "2"

    def test_custom_commands_subset(self):
        root = px(build_domain_check_with_fee(["example.mg"], commands=["create", "renew"]))
        commands = root.findall("epp:command/epp:extension/fee:check/fee:command", NS_MAP)
        assert len(commands) == 2
        assert {c.get("name") for c in commands} == {"create", "renew"}

    def test_has_cl_trid(self):
        root = px(build_domain_check_with_fee(["example.mg"]))
        assert root.find("epp:command/epp:clTRID", NS_MAP) is not None

    def test_cl_trid_unique(self):
        xml1 = build_domain_check_with_fee(["example.mg"])
        xml2 = build_domain_check_with_fee(["example.mg"])
        t1 = px(xml1).find("epp:command/epp:clTRID", NS_MAP)
        t2 = px(xml2).find("epp:command/epp:clTRID", NS_MAP)
        assert t1.text != t2.text

    def test_raises_if_no_names(self):
        with pytest.raises(ValueError):
            build_domain_check_with_fee([])


# ---------------------------------------------------------------------------
# Parseur — extraction de fee:chkData depuis la réponse
# ---------------------------------------------------------------------------

XML_FEE_RESPONSE = """<?xml version="1.0" encoding="UTF-8"?>
<epp xmlns="urn:ietf:params:xml:ns:epp-1.0">
  <response>
    <result code="1000">
      <msg>Command completed successfully</msg>
    </result>
    <resData>
      <domain:chkData xmlns:domain="urn:ietf:params:xml:ns:domain-1.0">
        <domain:cd>
          <domain:name avail="1">example.mg</domain:name>
        </domain:cd>
      </domain:chkData>
    </resData>
    <extension>
      <fee:chkData xmlns:fee="urn:ietf:params:xml:ns:epp:fee-1.0">
        <fee:currency>MGA</fee:currency>
        <fee:cd avail="1">
          <fee:objID>example.mg</fee:objID>
          <fee:class>standard</fee:class>
          <fee:command name="create">
            <fee:period unit="y">1</fee:period>
            <fee:fee>50000.00</fee:fee>
          </fee:command>
          <fee:command name="renew">
            <fee:period unit="y">1</fee:period>
            <fee:fee>45000.00</fee:fee>
          </fee:command>
          <fee:command name="transfer">
            <fee:fee>45000.00</fee:fee>
          </fee:command>
          <fee:command name="restore">
            <fee:fee>80000.00</fee:fee>
          </fee:command>
        </fee:cd>
      </fee:chkData>
    </extension>
    <trID>
      <clTRID>EPP-FEE-TEST-001</clTRID>
      <svTRID>SRV-FEE-20240115-001</svTRID>
    </trID>
  </response>
</epp>"""

XML_FEE_UNAVAILABLE = """<?xml version="1.0" encoding="UTF-8"?>
<epp xmlns="urn:ietf:params:xml:ns:epp-1.0">
  <response>
    <result code="1000"><msg>Command completed successfully</msg></result>
    <extension>
      <fee:chkData xmlns:fee="urn:ietf:params:xml:ns:epp:fee-1.0">
        <fee:currency>MGA</fee:currency>
        <fee:cd avail="0">
          <fee:objID>taken.mg</fee:objID>
          <fee:class>standard</fee:class>
          <fee:command name="create"><fee:fee>50000.00</fee:fee></fee:command>
        </fee:cd>
      </fee:chkData>
    </extension>
    <trID><svTRID>SRV-002</svTRID></trID>
  </response>
</epp>"""

XML_NO_FEE = """<?xml version="1.0" encoding="UTF-8"?>
<epp xmlns="urn:ietf:params:xml:ns:epp-1.0">
  <response>
    <result code="1000"><msg>Command completed successfully</msg></result>
    <trID><svTRID>SRV-003</svTRID></trID>
  </response>
</epp>"""


class TestParserFeeExtension:
    def test_fee_data_key_present(self):
        resp = parse(XML_FEE_RESPONSE)
        assert "feeData" in resp.data

    def test_currency_extracted(self):
        resp = parse(XML_FEE_RESPONSE)
        assert resp.data["feeData"]["currency"] == "MGA"

    def test_one_domain_in_domains(self):
        resp = parse(XML_FEE_RESPONSE)
        domains = resp.data["feeData"]["domains"]
        assert len(domains) == 1

    def test_domain_name_extracted(self):
        resp = parse(XML_FEE_RESPONSE)
        assert resp.data["feeData"]["domains"][0]["name"] == "example.mg"

    def test_domain_avail_true(self):
        resp = parse(XML_FEE_RESPONSE)
        assert resp.data["feeData"]["domains"][0]["avail"] is True

    def test_domain_class_extracted(self):
        resp = parse(XML_FEE_RESPONSE)
        assert resp.data["feeData"]["domains"][0]["class"] == "standard"

    def test_create_fee_extracted(self):
        resp = parse(XML_FEE_RESPONSE)
        cmds = resp.data["feeData"]["domains"][0]["commands"]
        assert cmds["create"]["fee"] == "50000.00"

    def test_renew_fee_extracted(self):
        resp = parse(XML_FEE_RESPONSE)
        cmds = resp.data["feeData"]["domains"][0]["commands"]
        assert cmds["renew"]["fee"] == "45000.00"

    def test_transfer_fee_extracted(self):
        resp = parse(XML_FEE_RESPONSE)
        cmds = resp.data["feeData"]["domains"][0]["commands"]
        assert cmds["transfer"]["fee"] == "45000.00"

    def test_restore_fee_extracted(self):
        resp = parse(XML_FEE_RESPONSE)
        cmds = resp.data["feeData"]["domains"][0]["commands"]
        assert cmds["restore"]["fee"] == "80000.00"

    def test_create_period_extracted(self):
        resp = parse(XML_FEE_RESPONSE)
        cmds = resp.data["feeData"]["domains"][0]["commands"]
        assert cmds["create"]["period"] == "1"
        assert cmds["create"]["period_unit"] == "y"

    def test_avail_false_when_unavailable(self):
        resp = parse(XML_FEE_UNAVAILABLE)
        assert resp.data["feeData"]["domains"][0]["avail"] is False

    def test_no_fee_data_without_extension(self):
        resp = parse(XML_NO_FEE)
        assert "feeData" not in resp.data

    def test_response_still_success(self):
        resp = parse(XML_FEE_RESPONSE)
        assert resp.is_success()
        assert resp.code == 1000

    def test_four_commands_in_response(self):
        resp = parse(XML_FEE_RESPONSE)
        cmds = resp.data["feeData"]["domains"][0]["commands"]
        assert set(cmds.keys()) == {"create", "renew", "transfer", "restore"}
