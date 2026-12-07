"""Tests des commandes EPP Grace Period RFC 3915 (rgp_commands) et du parseur d'extension."""

import pytest
from lxml import etree

from src.epp.rgp_commands import (
    build_domain_restore_request,
    build_domain_restore_report,
    RGP_NS,
    RGP_STATUSES,
    RGP_EXT_URI,
)
from src.epp.commands import EPP_NS
from src.epp.parser import parse, EppResponse

DOMAIN_NS = "urn:ietf:params:xml:ns:domain-1.0"

NS_MAP = {"epp": EPP_NS, "d": DOMAIN_NS, "rgp": RGP_NS}


def parse_xml(xml_str: str) -> etree._Element:
    return etree.fromstring(xml_str.encode("utf-8"))


# ---------------------------------------------------------------------------
# Constantes RFC 3915
# ---------------------------------------------------------------------------

class TestRgpConstants:
    def test_rgp_ns_value(self):
        assert RGP_NS == "urn:ietf:params:xml:ns:rgp-1.0"

    def test_rgp_ext_uri(self):
        assert RGP_EXT_URI == RGP_NS

    def test_all_seven_statuses_defined(self):
        expected = {
            "addGracePeriod", "autoRenewGracePeriod", "renewGracePeriod",
            "transferGracePeriod", "redemptionGracePeriod",
            "pendingRestore", "pendingDelete",
        }
        assert set(RGP_STATUSES) == expected


# ---------------------------------------------------------------------------
# build_domain_restore_request
# ---------------------------------------------------------------------------

class TestRestoreRequest:
    def test_is_valid_xml(self):
        assert parse_xml(build_domain_restore_request("example.mg")) is not None

    def test_domain_name_present(self):
        root = parse_xml(build_domain_restore_request("example.mg"))
        name = root.find("epp:command/epp:update/d:update/d:name", NS_MAP)
        assert name is not None
        assert name.text == "example.mg"

    def test_domain_chg_present(self):
        root = parse_xml(build_domain_restore_request("example.mg"))
        chg = root.find("epp:command/epp:update/d:update/d:chg", NS_MAP)
        assert chg is not None

    def test_extension_present(self):
        root = parse_xml(build_domain_restore_request("example.mg"))
        ext = root.find("epp:command/epp:extension", NS_MAP)
        assert ext is not None

    def test_rgp_update_present(self):
        root = parse_xml(build_domain_restore_request("example.mg"))
        rgp_update = root.find("epp:command/epp:extension/rgp:update", NS_MAP)
        assert rgp_update is not None

    def test_restore_op_is_request(self):
        root = parse_xml(build_domain_restore_request("example.mg"))
        restore = root.find(
            "epp:command/epp:extension/rgp:update/rgp:restore", NS_MAP
        )
        assert restore is not None
        assert restore.get("op") == "request"

    def test_has_cl_trid(self):
        root = parse_xml(build_domain_restore_request("example.mg"))
        assert root.find("epp:command/epp:clTRID", NS_MAP) is not None

    def test_cl_trid_unique(self):
        xml1 = build_domain_restore_request("a.mg")
        xml2 = build_domain_restore_request("a.mg")
        r1 = parse_xml(xml1).find("epp:command/epp:clTRID", NS_MAP)
        r2 = parse_xml(xml2).find("epp:command/epp:clTRID", NS_MAP)
        assert r1.text != r2.text


# ---------------------------------------------------------------------------
# build_domain_restore_report
# ---------------------------------------------------------------------------

REPORT_KWARGS = dict(
    name="example.mg",
    pre_data="Pre-delete WHOIS snapshot",
    post_data="Post-restore WHOIS data",
    del_time="2024-01-10T22:00:00.0Z",
    rest_time="2024-02-05T14:30:00.0Z",
    rest_reason="Registrant error",
    statement1="Ce registrar restaure ce domaine pour le détenteur légitime",
    statement2="Les informations de ce rapport sont exactes",
)


class TestRestoreReport:
    def test_is_valid_xml(self):
        assert parse_xml(build_domain_restore_report(**REPORT_KWARGS)) is not None

    def test_domain_name(self):
        root = parse_xml(build_domain_restore_report(**REPORT_KWARGS))
        name = root.find("epp:command/epp:update/d:update/d:name", NS_MAP)
        assert name is not None and name.text == "example.mg"

    def test_restore_op_is_report(self):
        root = parse_xml(build_domain_restore_report(**REPORT_KWARGS))
        restore = root.find(
            "epp:command/epp:extension/rgp:update/rgp:restore", NS_MAP
        )
        assert restore is not None
        assert restore.get("op") == "report"

    def test_report_element_present(self):
        root = parse_xml(build_domain_restore_report(**REPORT_KWARGS))
        report = root.find(
            "epp:command/epp:extension/rgp:update/rgp:restore/rgp:report", NS_MAP
        )
        assert report is not None

    def test_pre_data(self):
        root = parse_xml(build_domain_restore_report(**REPORT_KWARGS))
        el = root.find(
            "epp:command/epp:extension/rgp:update/rgp:restore/rgp:report/rgp:preData",
            NS_MAP,
        )
        assert el is not None and el.text == "Pre-delete WHOIS snapshot"

    def test_post_data(self):
        root = parse_xml(build_domain_restore_report(**REPORT_KWARGS))
        el = root.find(
            "epp:command/epp:extension/rgp:update/rgp:restore/rgp:report/rgp:postData",
            NS_MAP,
        )
        assert el is not None and el.text == "Post-restore WHOIS data"

    def test_del_time(self):
        root = parse_xml(build_domain_restore_report(**REPORT_KWARGS))
        el = root.find(
            "epp:command/epp:extension/rgp:update/rgp:restore/rgp:report/rgp:delTime",
            NS_MAP,
        )
        assert el is not None and el.text == "2024-01-10T22:00:00.0Z"

    def test_rest_time(self):
        root = parse_xml(build_domain_restore_report(**REPORT_KWARGS))
        el = root.find(
            "epp:command/epp:extension/rgp:update/rgp:restore/rgp:report/rgp:restTime",
            NS_MAP,
        )
        assert el is not None and el.text == "2024-02-05T14:30:00.0Z"

    def test_rest_reason(self):
        root = parse_xml(build_domain_restore_report(**REPORT_KWARGS))
        el = root.find(
            "epp:command/epp:extension/rgp:update/rgp:restore/rgp:report/rgp:restReason",
            NS_MAP,
        )
        assert el is not None and el.text == "Registrant error"

    def test_two_statements(self):
        root = parse_xml(build_domain_restore_report(**REPORT_KWARGS))
        stmts = root.findall(
            "epp:command/epp:extension/rgp:update/rgp:restore/rgp:report/rgp:statement",
            NS_MAP,
        )
        assert len(stmts) == 2
        assert stmts[0].text == REPORT_KWARGS["statement1"]
        assert stmts[1].text == REPORT_KWARGS["statement2"]

    def test_other_absent_when_none(self):
        root = parse_xml(build_domain_restore_report(**REPORT_KWARGS))
        other = root.find(
            "epp:command/epp:extension/rgp:update/rgp:restore/rgp:report/rgp:other",
            NS_MAP,
        )
        assert other is None

    def test_other_present_when_provided(self):
        xml = build_domain_restore_report(**REPORT_KWARGS, other="Informations supplémentaires")
        root = parse_xml(xml)
        other = root.find(
            "epp:command/epp:extension/rgp:update/rgp:restore/rgp:report/rgp:other",
            NS_MAP,
        )
        assert other is not None and other.text == "Informations supplémentaires"

    def test_has_cl_trid(self):
        root = parse_xml(build_domain_restore_report(**REPORT_KWARGS))
        assert root.find("epp:command/epp:clTRID", NS_MAP) is not None


# ---------------------------------------------------------------------------
# Parseur — extraction des statuts RGP depuis <extension>
# ---------------------------------------------------------------------------

XML_DOMAIN_INFO_RGP_REDEMPTION = """<?xml version="1.0" encoding="UTF-8"?>
<epp xmlns="urn:ietf:params:xml:ns:epp-1.0">
  <response>
    <result code="1000">
      <msg>Command completed successfully</msg>
    </result>
    <resData>
      <domain:infData xmlns:domain="urn:ietf:params:xml:ns:domain-1.0">
        <domain:name>example.mg</domain:name>
        <domain:roid>D-12345</domain:roid>
        <domain:status s="pendingDelete"/>
      </domain:infData>
    </resData>
    <extension>
      <rgp:infData xmlns:rgp="urn:ietf:params:xml:ns:rgp-1.0">
        <rgp:rgpStatus s="redemptionGracePeriod"/>
      </rgp:infData>
    </extension>
    <trID>
      <clTRID>EPP-TEST-001</clTRID>
      <svTRID>SRV-20240115-001</svTRID>
    </trID>
  </response>
</epp>"""

XML_DOMAIN_INFO_RGP_PENDING_DELETE = """<?xml version="1.0" encoding="UTF-8"?>
<epp xmlns="urn:ietf:params:xml:ns:epp-1.0">
  <response>
    <result code="1000">
      <msg>Command completed successfully</msg>
    </result>
    <extension>
      <rgp:infData xmlns:rgp="urn:ietf:params:xml:ns:rgp-1.0">
        <rgp:rgpStatus s="pendingDelete"/>
      </rgp:infData>
    </extension>
    <trID><svTRID>SRV-002</svTRID></trID>
  </response>
</epp>"""

XML_DOMAIN_INFO_RGP_MULTIPLE = """<?xml version="1.0" encoding="UTF-8"?>
<epp xmlns="urn:ietf:params:xml:ns:epp-1.0">
  <response>
    <result code="1000">
      <msg>Command completed successfully</msg>
    </result>
    <extension>
      <rgp:infData xmlns:rgp="urn:ietf:params:xml:ns:rgp-1.0">
        <rgp:rgpStatus s="redemptionGracePeriod"/>
        <rgp:rgpStatus s="pendingRestore"/>
      </rgp:infData>
    </extension>
    <trID><svTRID>SRV-003</svTRID></trID>
  </response>
</epp>"""

XML_NO_RGP = """<?xml version="1.0" encoding="UTF-8"?>
<epp xmlns="urn:ietf:params:xml:ns:epp-1.0">
  <response>
    <result code="1000">
      <msg>Command completed successfully</msg>
    </result>
    <trID><svTRID>SRV-004</svTRID></trID>
  </response>
</epp>"""

XML_DOMAIN_INFO_ADD_GRACE = """<?xml version="1.0" encoding="UTF-8"?>
<epp xmlns="urn:ietf:params:xml:ns:epp-1.0">
  <response>
    <result code="1000">
      <msg>Command completed successfully</msg>
    </result>
    <extension>
      <rgp:infData xmlns:rgp="urn:ietf:params:xml:ns:rgp-1.0">
        <rgp:rgpStatus s="addGracePeriod"/>
      </rgp:infData>
    </extension>
    <trID><svTRID>SRV-005</svTRID></trID>
  </response>
</epp>"""


class TestParserRgpExtension:
    def test_redemption_grace_period_detected(self):
        resp = parse(XML_DOMAIN_INFO_RGP_REDEMPTION)
        assert "rgpStatuses" in resp.data
        assert "redemptionGracePeriod" in resp.data["rgpStatuses"]

    def test_pending_delete_detected(self):
        resp = parse(XML_DOMAIN_INFO_RGP_PENDING_DELETE)
        assert resp.data.get("rgpStatuses") == ["pendingDelete"]

    def test_multiple_statuses(self):
        resp = parse(XML_DOMAIN_INFO_RGP_MULTIPLE)
        statuses = resp.data.get("rgpStatuses", [])
        assert "redemptionGracePeriod" in statuses
        assert "pendingRestore" in statuses
        assert len(statuses) == 2

    def test_no_rgp_no_key(self):
        resp = parse(XML_NO_RGP)
        assert "rgpStatuses" not in resp.data

    def test_add_grace_period(self):
        resp = parse(XML_DOMAIN_INFO_ADD_GRACE)
        assert resp.data.get("rgpStatuses") == ["addGracePeriod"]

    def test_extension_raw_xml_stored(self):
        resp = parse(XML_DOMAIN_INFO_RGP_REDEMPTION)
        assert "extension" in resp.data
        assert "rgp:infData" in resp.data["extension"] or "infData" in resp.data["extension"]

    def test_response_still_success(self):
        resp = parse(XML_DOMAIN_INFO_RGP_REDEMPTION)
        assert resp.is_success()
        assert resp.code == 1000

    def test_response_data_not_lost(self):
        resp = parse(XML_DOMAIN_INFO_RGP_REDEMPTION)
        assert "resData" in resp.data
        assert resp.data.get("svTRID") == "SRV-20240115-001"
