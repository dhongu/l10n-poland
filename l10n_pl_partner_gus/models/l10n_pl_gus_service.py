# ©  2026 Terrabit
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

import logging
import re

import requests
from lxml import etree
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

# GUS REGON web service (BIR1), version 1.1 interface with the 1.2 reports (PKD 2025)
GUS_URL = "https://wyszukiwarkaregon.stat.gov.pl/wsBIR/UslugaBIRzewnPubl.svc"
GUS_TEST_URL = "https://wyszukiwarkaregontest.stat.gov.pl/wsBIR/UslugaBIRzewnPubl.svc"
# Public key of the test environment, published in the GUS technical instructions
GUS_TEST_KEY = "abcde12345abcde12345"
# Somebody waits for the answer on the contact form
GUS_TIMEOUT = 10

NS_SOAP = "http://www.w3.org/2003/05/soap-envelope"
NS_WSA = "http://www.w3.org/2005/08/addressing"
NS_PUBL = "http://CIS/BIR/PUBL/2014/07"
NS_DATA = "http://CIS/BIR/PUBL/2014/07/DataContract"
NS_BIR = "http://CIS/BIR/2014/07"
ACTION_PUBL = "http://CIS/BIR/PUBL/2014/07/IUslugaBIRzewnPubl/"
ACTION_BIR = "http://CIS/BIR/2014/07/IUslugaBIR/"

# Search answer: no entity for the criteria
GUS_NOT_FOUND = "4"
# Full report for each entity type (Typ) and kind of activity (SilosID) of the search answer
REPORTS = {
    ("P", "6"): ("BIR12OsPrawna", "praw_"),
    ("F", "1"): ("BIR12OsFizycznaDzialalnoscCeidg", "fiz_"),
    ("F", "2"): ("BIR12OsFizycznaDzialalnoscRolnicza", "fiz_"),
    ("F", "3"): ("BIR12OsFizycznaDzialalnoscPozostala", "fiz_"),
    ("F", "4"): ("BIR12OsFizycznaDzialalnoscSkreslonaDo20141108", "fiz_"),
    ("LP", "6"): ("BIR12JednLokalnaOsPrawnej", "lokpraw_"),
    ("LF", "1"): ("BIR12JednLokalnaOsFizycznej", "lokfiz_"),
    ("LF", "2"): ("BIR12JednLokalnaOsFizycznej", "lokfiz_"),
    ("LF", "3"): ("BIR12JednLokalnaOsFizycznej", "lokfiz_"),
}
# Which entity is filled in when GUS returns several: the entity before its local units, and for a
# sole trader the CEIDG activity, then the agricultural, the other and the struck-off one
CHOICE_ORDER = [
    ("P", "6"),
    ("F", "1"),
    ("F", "2"),
    ("F", "3"),
    ("F", "4"),
    ("LP", "6"),
    ("LF", "1"),
    ("LF", "2"),
    ("LF", "3"),
]
# Dates after which the entity (or the activity) is no longer active
END_DATES = (
    "dataZakonczeniaDzialalnosci",
    "dataSkresleniaZRegon",
    "dataSkresleniaDzialalnosciZRegon",
    "dataOrzeczeniaOUpadlosci",
    "dataZakonczeniaPostepowaniaUpadlosciowego",
)
# MF white list (Wykaz podatników VAT): public service of the Polish Ministry of Finance, without a key
WHITE_LIST_URL = "https://wykazpodatnikowvat.mf.gov.pl/api/search/nips/"
# Status of the MF white list
WHITE_LIST_STATUS = {"Czynny": "active", "Zwolniony": "exempt"}
SOAP_ENVELOPE_RE = re.compile(rb"<(?:\w+:)?Envelope\b.*</(?:\w+:)?Envelope>", re.DOTALL)


class GusError(Exception):
    """GUS did not answer, or answered with something that is not a result"""


class L10nPlGusService(models.AbstractModel):
    _name = "l10n.pl.gus.service"
    _description = "GUS REGON lookup"

    # ------------------------------------------------------------------ SOAP

    @api.model
    def _envelope(self, url, action, body):
        envelope = etree.Element(f"{{{NS_SOAP}}}Envelope", nsmap={"soap": NS_SOAP})
        header = etree.SubElement(envelope, f"{{{NS_SOAP}}}Header", nsmap={"wsa": NS_WSA})
        etree.SubElement(header, f"{{{NS_WSA}}}Action").text = action
        etree.SubElement(header, f"{{{NS_WSA}}}To").text = url
        etree.SubElement(envelope, f"{{{NS_SOAP}}}Body").append(body)
        return etree.tostring(envelope, encoding="utf-8")

    @api.model
    def _call(self, url, method, params, sid=None):
        """Call ``method`` and return the text of its ``<method>Result`` element.

        ``params`` is a list of ``(name, value)``; a value that is a dict becomes a structure of the
        DataContract namespace (the search parameters).
        """
        namespace, action = (NS_BIR, ACTION_BIR) if method == "GetValue" else (NS_PUBL, ACTION_PUBL)
        body = etree.Element(f"{{{namespace}}}{method}", nsmap={"ns": namespace, "dat": NS_DATA})
        for name, value in params:
            node = etree.SubElement(body, f"{{{namespace}}}{name}")
            if isinstance(value, dict):
                for key, item in value.items():
                    etree.SubElement(node, f"{{{NS_DATA}}}{key}").text = item
            else:
                node.text = value
        headers = {"Content-Type": "application/soap+xml; charset=utf-8"}
        if sid:
            headers["sid"] = sid
        timeout = int(self.env["ir.config_parameter"].sudo().get_param("l10n_pl_partner_gus.timeout", GUS_TIMEOUT))
        try:
            response = requests.post(
                url, data=self._envelope(url, action + method, body), headers=headers, timeout=timeout
            )
            response.raise_for_status()
        except requests.RequestException as error:
            raise GusError(str(error)) from error
        return self._parse_result(response.content, namespace, method)

    @api.model
    def _parse_result(self, content, namespace, method):
        """The answer is MTOM (``multipart/related``): the SOAP envelope is one part of the body"""
        match = SOAP_ENVELOPE_RE.search(content or b"")
        if not match:
            raise GusError("No SOAP envelope in the GUS answer")
        try:
            envelope = etree.fromstring(match.group(0))
        except etree.XMLSyntaxError as error:
            raise GusError(str(error)) from error
        result = envelope.find(f".//{{{namespace}}}{method}Result")
        if result is None:
            fault = envelope.find(f".//{{{NS_SOAP}}}Text")
            raise GusError(fault.text if fault is not None else f"No {method}Result in the GUS answer")
        return (result.text or "").strip()

    @api.model
    def _parse_rows(self, text):
        """``<root><dane>…</dane>…</root>`` → list of dicts (empty values left out)"""
        if not text:
            return []
        try:
            root = etree.fromstring(text.encode())
        except etree.XMLSyntaxError as error:
            raise GusError(str(error)) from error
        return [
            {child.tag: (child.text or "").strip() for child in row if (child.text or "").strip()}
            for row in root.iter("dane")
        ]

    # --------------------------------------------------------------- session

    @api.model
    def _get_access(self, company):
        """``(url, key)`` of the company's GUS environment"""
        company = company.sudo()
        if company.l10n_pl_gus_test_mode:
            return GUS_TEST_URL, GUS_TEST_KEY
        if not company.l10n_pl_gus_api_key:
            raise UserError(self.env._("Set the GUS API key in Settings."))
        return GUS_URL, company.l10n_pl_gus_api_key.strip()

    @api.model
    def lookup(self, company, nip=None, regon=None, krs=None):
        """Search GUS by one identifier and read the full report of the entity found.

        :return: ``None`` when nothing is found, else a dict with ``entity`` (the search row),
            ``report`` (the full report, keys without their prefix) and ``report_name``
        :raise UserError: no key, key refused, or GUS not available
        """
        url, key = self._get_access(company)
        if nip:
            criteria = {"Nip": nip}
        elif regon:
            criteria = {"Regon": regon}
        else:
            criteria = {"Krs": krs}
        try:
            sid = self._call(url, "Zaloguj", [("pKluczUzytkownika", key)])
        except GusError as error:
            _logger.warning("GUS login failed: %s", error)
            raise UserError(self.env._("GUS is not available, try again later.")) from error
        if not sid:
            raise UserError(self.env._("GUS refused the API key. Check it in Settings."))
        try:
            rows = self._parse_rows(self._call(url, "DaneSzukajPodmioty", [("pParametryWyszukiwania", criteria)], sid))
            rows = [row for row in rows if row.get("ErrorCode") != GUS_NOT_FOUND]
            if any(row.get("ErrorCode") for row in rows):
                raise GusError(rows[0].get("ErrorMessageEn") or rows[0].get("ErrorCode"))
            entity = self._choose(rows)
            if not entity:
                return None
            report_name, prefix = REPORTS.get((entity.get("Typ"), entity.get("SilosID")), (None, None))
            if not report_name:
                raise GusError(f"no report for Typ {entity.get('Typ')} / SilosID {entity.get('SilosID')}")
            report_rows = self._parse_rows(
                self._call(
                    url, "DanePobierzPelnyRaport", [("pRegon", entity["Regon"]), ("pNazwaRaportu", report_name)], sid
                )
            )
            report = {}
            if report_rows and not report_rows[0].get("ErrorCode"):
                report = {
                    re.sub(rf"^(?:{prefix}|fizC_|lokfizC_)", "", name): value for name, value in report_rows[0].items()
                }
            return {"entity": entity, "report": report, "report_name": report_name}
        except GusError as error:
            _logger.warning("GUS search %s failed: %s", criteria, error)
            raise UserError(self.env._("GUS is not available, try again later.")) from error
        finally:
            try:
                self._call(url, "Wyloguj", [("pIdentyfikatorSesji", sid)], sid)
            except GusError as error:
                _logger.info("GUS logout failed: %s", error)

    @api.model
    def _choose(self, rows):
        by_kind = {(row.get("Typ"), row.get("SilosID")): row for row in rows}
        return next((by_kind[kind] for kind in CHOICE_ORDER if kind in by_kind), None)

    # --------------------------------------------------------------- mapping

    @api.model
    def _format_zip(self, zip_code):
        digits = re.sub(r"\D", "", zip_code or "")
        return f"{digits[:2]}-{digits[2:]}" if len(digits) == 5 else (zip_code or "")

    @api.model
    def prepare_partner_values(self, found):
        """Values for ``res.partner.write`` from the result of :meth:`lookup`"""
        entity, report = found["entity"], found["report"]

        def get(name, search_name=None):
            return report.get(name) or (entity.get(search_name) if search_name else "") or ""

        country = self.env.ref("base.pl")
        number = get("adSiedzNumerNieruchomosci", "NrNieruchomosci")
        unit = get("adSiedzNumerLokalu", "NrLokalu")
        house = f"{number}/{unit}" if number and unit else number or unit
        street_name = get("adSiedzUlica_Nazwa", "Ulica")
        locality = get("adSiedzMiejscowosc_Nazwa", "Miejscowosc")
        post_town = get("adSiedzMiejscowoscPoczty_Nazwa", "MiejscowoscPoczty") or locality
        street2 = ""
        if street_name:
            street = f"{street_name} {house}".strip()
            if locality and locality != post_town:
                street2 = locality
        else:
            # A locality without streets: "Wola Mała 12", then the postal code and the post town
            street = f"{locality} {house}".strip() if locality != post_town else f"{post_town} {house}".strip()
        state_name = get("adSiedzWojewodztwo_Nazwa", "Wojewodztwo")
        state = state_name and self.env["res.country.state"].search(
            [("country_id", "=", country.id), ("name", "=ilike", state_name)], limit=1
        )
        nip = get("nip", "Nip")
        values = {
            "name": get("nazwa", "Nazwa"),
            "is_company": True,
            "street": street,
            "street2": street2,
            "zip": self._format_zip(get("adSiedzKodPocztowy", "KodPocztowy")),
            "city": post_town,
            "state_id": state.id if state else False,
            "country_id": country.id,
            "l10n_pl_regon": get("regon9") or get("regon14") or entity.get("Regon") or "",
        }
        if nip:
            values["vat"] = f"PL{nip}"
        if krs := self._krs(found):
            values["l10n_pl_krs"] = krs
        for field, name in (
            ("phone", "numerTelefonu"),
            ("email", "adresEmail"),
            ("website", "adresStronyinternetowej"),
        ):
            if report.get(name):
                values[field] = report[name].lower() if field != "phone" else report[name]
        if city := self._city(country, values["zip"], post_town):
            values["city_id"] = city.id
        return {key: value for key, value in values.items() if value or key in ("street2", "state_id")}

    @api.model
    def _city(self, country, zip_code, name):
        """The city of the list (``base_address_extended``, e.g. with ``l10n_pl_zip``), when there is one"""
        if "city_id" not in self.env["res.partner"]._fields or not name:
            return None
        City = self.env["res.city"]
        domain = [("country_id", "=", country.id), ("name", "=ilike", name)]
        return City.search(domain + [("zipcode", "=", zip_code)], limit=1) or City.search(domain, limit=1)

    @api.model
    def _krs(self, found):
        """The register number of a legal person, when its register is the KRS"""
        if not found["report_name"].startswith("BIR12OsPrawna"):
            return ""
        report = found["report"]
        number = re.sub(r"\D", "", report.get("numerWRejestrzeEwidencji", ""))
        in_krs = (
            "KRAJOWEGO REJESTRU SĄDOWEGO" in report.get("organRejestrowy_Nazwa", "").upper()
            or report.get("rodzajRejestruEwidencji_Symbol") == "138"
        )
        return number if in_krs and len(number) == 10 else ""

    @api.model
    def inactive_since(self, found):
        """The date the entity stopped being active in REGON (end, strike-off, bankruptcy), or ``""``"""
        report = found["report"]
        dates = [report[name] for name in END_DATES if report.get(name)]
        if not dates and found["entity"].get("DataZakonczeniaDzialalnosci"):
            dates = [found["entity"]["DataZakonczeniaDzialalnosci"]]
        return min(dates) if dates else ""

    # ------------------------------------------------------------ white list

    @api.model
    def white_list(self, nip):
        """VAT status and bank accounts from the white list of the Ministry of Finance (MF).

        The service is called directly: the client of ``l10n_pl_bank_verification`` goes through the Odoo
        IAP, which only checks (NIP, account) pairs and does not list the accounts.

        :return: ``None`` when the white list did not answer, else a dict with ``status`` (``active``,
            ``exempt`` or ``not_registered``) and ``accounts`` (26-digit account numbers)
        """
        try:
            response = requests.get(
                f"{WHITE_LIST_URL}{nip}",
                params={"date": fields.Date.to_string(fields.Date.context_today(self))},
                timeout=GUS_TIMEOUT,
            )
            response.raise_for_status()
            entries = (response.json().get("result") or {}).get("entries") or []
        except (requests.RequestException, ValueError, AttributeError) as error:
            _logger.warning("White list did not answer for NIP %s: %s", nip, error)
            return None
        entry = entries[0] if entries else {}
        if entry.get("error") and entry["error"].get("code") not in ("WL-113", "WL-115"):
            return None
        subject = (entry.get("subjects") or [{}])[0] if not entry.get("error") else {}
        return {
            "status": WHITE_LIST_STATUS.get(subject.get("statusVat"), "not_registered"),
            "accounts": subject.get("accountNumbers") or [],
        }

    @api.model
    def changes_note(self, partner, values):
        """HTML list items with the previous values of the fields that ``values`` changes"""
        lines = []
        for name, value in values.items():
            field = partner._fields[name]
            old = partner[name]
            if field.type == "boolean" or not old:
                continue
            if field.type == "many2one":
                new = self.env[field.comodel_name].browse(value)
                if old == new:
                    continue
                old, new = old.display_name, new.display_name
            elif old == value:
                continue
            else:
                new = value
            lines.append(Markup("<li>%s: %s → %s</li>") % (field.string, old, new or ""))
        return Markup("").join(lines)
