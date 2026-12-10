# ©  2026 Terrabit
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
#
# Capturi de ecran pentru readme/USAGE.md și pentru fișa consultant (readme/FISA_CONSULTANT.md),
# doar în EN, în static/description/en/ (modul pentru Polonia: fără set RO), plus en/demo.gif.
#
# GUS și lista albă (Biała lista) sunt mockuite în proces: răspunsurile sunt cele din
# test_gus_lookup (date de exemplu, în formatul real al serviciilor).
#
# Rulare — RESTRÂNSĂ LA CLASĂ, altfel se rescriu capturile tuturor modulelor cu test de fișe:
#   ./odoo/odoo-bin -c odoo.conf -d <db> -i l10n_pl_partner_gus,contacts,deltatech_doc_screenshots \
#       --test-tags=/l10n_pl_partner_gus:TestPlGusScreenshots --stop-after-init
import re
import unittest
from unittest.mock import MagicMock, patch

import requests

from odoo.tests import tagged

from .test_gus_lookup import NOT_FOUND, REPORT_P, SEARCH_F, SEARCH_P, FakeGus, white_list

try:
    from odoo.addons.deltatech_doc_screenshots.tests.screenshot_case import ScreenshotCase
except ImportError:
    try:
        from odoo.addons.l10n_ro_doc_screenshots.tests.screenshot_case import ScreenshotCase
    except ImportError:
        ScreenshotCase = None

NIP_ACTIVE = "5261040828"
NIP_ENDED = "9542300619"
NIP_UNKNOWN = "1231231237"
NIP_REGON = "7792433421"
REGON_ONLY = "630303738"
NIP_OLD = "5272525995"
ACCOUNTS = ("12102010260000042270201111", "70109010140000071219812874")

# Sole trader whose CEIDG activity ended: same NIP as the trader of test_gus_lookup
REPORT_ENDED = """<root><dane><fiz_regon9>276592498</fiz_regon9><fiz_nazwa>JAN TESTOWY USŁUGI</fiz_nazwa>
<fiz_dataZakonczeniaDzialalnosci>2024-03-31</fiz_dataZakonczeniaDzialalnosci>
<fiz_adSiedzKodPocztowy>23213</fiz_adSiedzKodPocztowy><fiz_adSiedzNumerNieruchomosci>12</fiz_adSiedzNumerNieruchomosci>
<fiz_adSiedzWojewodztwo_Nazwa>LUBELSKIE</fiz_adSiedzWojewodztwo_Nazwa>
<fiz_adSiedzMiejscowosc_Nazwa>Wola Mała</fiz_adSiedzMiejscowosc_Nazwa>
<fiz_adSiedzMiejscowoscPoczty_Nazwa>Zakrzówek</fiz_adSiedzMiejscowoscPoczty_Nazwa></dane></root>"""


class RoutingGus(FakeGus):
    """Answers by the NIP searched: a company, a sole trader who ended, an unknown NIP"""

    ANSWERS = {
        # GUS is an office, not in the KRS; its building has no unit number
        NIP_ACTIVE: (
            SEARCH_P,
            re.sub(
                r"<praw_(numerWRejestrzeEwidencji|organRejestrowy_Nazwa|rodzajRejestruEwidencji_Symbol|adSiedzNumerLokalu)>[^<]*</praw_\1>",
                "",
                REPORT_P.format(end=""),
            ),
        ),
        REGON_ONLY: tuple(
            text.replace(NIP_ACTIVE, NIP_REGON)
            .replace("000331501", REGON_ONLY)
            .replace("GŁÓWNY URZĄD STATYSTYCZNY", "PRZYKŁAD SPÓŁKA AKCYJNA")
            .replace("0000135115", "0000140528")
            .replace("ul. Test-Krucza", "ul. Przykładowa")
            .replace("SEKRETARIAT@EXAMPLE.PL", "BIURO@PRZYKLAD.PL")
            .replace("226083000", "618501200")
            for text in (SEARCH_P, REPORT_P.format(end=""))
        ),
        NIP_ENDED: (SEARCH_F.split("</dane>", 1)[1].join(["<root>", ""]), REPORT_ENDED),
        NIP_UNKNOWN: (NOT_FOUND, ""),
        NIP_OLD: tuple(
            text.replace(NIP_ACTIVE, NIP_OLD)
            .replace("000331501", "012100784")
            .replace("GŁÓWNY URZĄD STATYSTYCZNY", "EXAMPLE SPÓŁKA Z OGRANICZONĄ ODPOWIEDZIALNOŚCIĄ")
            .replace("0000135115", "0000231744")
            .replace("ul. Test-Krucza", "ul. Wspólna")
            .replace("SEKRETARIAT@EXAMPLE.PL", "OFFICE@EXAMPLE-SP.PL")
            .replace("226083000", "225551234")
            for text in (SEARCH_P, REPORT_P.format(end=""))
        ),
    }

    def __call__(self, url, data=None, headers=None, timeout=None):
        for nip, (search, report) in self.ANSWERS.items():
            if f">{nip}<".encode() in data:
                self.answers["DaneSzukajPodmioty"] = search
                self.answers["DanePobierzPelnyRaport"] = report
        return super().__call__(url, data=data, headers=headers, timeout=timeout)


def fake_white_list(endpoint, params=None):
    nip = endpoint.rsplit("/", 1)[-1]
    if nip == NIP_ENDED:
        return white_list(status=None, accounts=(), nip=nip)
    if nip == NIP_REGON:
        return white_list(accounts=("83114020040000330277718510",), nip=nip)
    if nip == NIP_OLD:
        return white_list(accounts=("61109010140000071219812874",), nip=nip)
    return white_list(accounts=ACCOUNTS, nip=nip)


# opens the groups of the contacts list, one after the other
OPEN_GROUPS = """
async () => {
    for (const header of document.querySelectorAll(".o_group_header")) {
        header.click();
        await new Promise((resolve) => setTimeout(resolve, 800));
    }
}
"""

FETCH = "button[name='action_l10n_pl_fetch_gus']"
AFTER_FETCH = ["div[name='name']", "div[name='street']", "div[name='l10n_pl_regon']", "div[name='l10n_pl_krs']"]


@tagged("-at_install", "post_install", "fise_screenshots")
class TestPlGusScreenshots(ScreenshotCase or object):
    screenshots_module = "l10n_pl_partner_gus"

    @classmethod
    def setUpClass(cls):
        if ScreenshotCase is None:
            raise unittest.SkipTest("deltatech_doc_screenshots indisponibil")
        super().setUpClass()
        env = cls.env
        poland = env.ref("base.pl")
        env.company.write(
            {
                "name": "PL Company Sp. z o.o.",
                "country_id": poland.id,
                "account_fiscal_country_id": poland.id,
                "l10n_pl_gus_api_key": "KEY45678901234567890",
            }
        )
        fake_requests = MagicMock(post=RoutingGus(), RequestException=requests.RequestException)
        verification = env.registry["l10n_pl.bank.account.verification"]
        for patcher in (
            patch("odoo.addons.l10n_pl_partner_gus.models.l10n_pl_gus_service.requests", fake_requests),
            patch.object(verification, "_make_request", side_effect=fake_white_list),
        ):
            patcher.start()
            cls.addClassCleanup(patcher.stop)
        Partner = env["res.partner"]
        cls.new_partner = Partner.create({"name": "New customer", "is_company": True, "vat": NIP_ACTIVE})
        cls.old_partner = Partner.create(
            {
                "name": "Example (old name)",
                "is_company": True,
                "vat": f"PL{NIP_OLD}",
                "street": "Old Street 1",
                "city": "Kraków",
                "country_id": poland.id,
            }
        )
        cls.old_partner.action_l10n_pl_fetch_gus()
        cls.ended_partner = Partner.create({"name": "Jan Testowy", "is_company": True, "vat": NIP_ENDED})
        cls.regon_partner = Partner.create(
            {"name": "Customer by REGON", "is_company": True, "l10n_pl_regon": REGON_ONLY}
        )
        cls.unknown_partner = Partner.create({"name": "Unknown company", "is_company": True, "vat": NIP_UNKNOWN})
        cls.menu = env.ref("contacts.menu_contacts")
        cls.settings_action = env.ref("account.action_account_config")
        cls.list_action = env["ir.actions.act_window"].create(
            {
                "name": "Contacts",
                "res_model": "res.partner",
                "view_mode": "list,form",
                "domain": [("is_company", "=", True), ("l10n_pl_vat_status", "!=", False)],
                "context": {"search_default_group_l10n_pl_vat_status": 1},
            }
        )
        env.flush_all()

    def _form_url(self, partner):
        return f"id={partner.id}&model=res.partner&view_type=form&menu_id={self.menu.id}"

    def _shots(self):
        return [
            {
                "url": f"action={self.settings_action.id}",
                "name": "01_settings_gus.png",
                "wait": "#l10n_pl_gus",
                "eval": "() => document.querySelector('#l10n_pl_gus').scrollIntoView({block: 'center'})",
                "highlight": [
                    "#l10n_pl_gus div[name='l10n_pl_gus_api_key']",
                    "#l10n_pl_gus div[name='l10n_pl_gus_test_mode']",
                ],
                "timeout": 60000,
            },
            {
                "url": self._form_url(self.new_partner),
                "name": "02_contact_before_fetch.png",
                "wait": FETCH,
                "highlight": ["div[name='vat']", FETCH],
            },
            {
                "url": self._form_url(self.new_partner),
                "name": "03_contact_after_fetch.png",
                "wait": FETCH,
                "click_btn": FETCH,
                "highlight": AFTER_FETCH + ["div[name='l10n_pl_vat_status']"],
                "settle": 3000,
            },
            {
                "url": self._form_url(self.regon_partner),
                "name": "04_contact_regon_only.png",
                "wait": FETCH,
                "click_btn": FETCH,
                "settle": 3000,
            },
            {
                "url": self._form_url(self.old_partner),
                "name": "05_chatter_note.png",
                "wait": ".o-mail-Message",
                "highlight": ".o-mail-Message:has-text('Data fetched from GUS REGON')",
                "hide_chatter": False,
            },
            {
                "url": self._form_url(self.old_partner),
                "name": "06_bank_accounts.png",
                "wait": FETCH,
                "click_tab": "Invoicing",
                # the tab renders after the click: wait before the highlight is drawn
                "eval": "() => true",
                "eval_wait": 2000,
                "highlight": "div[name='bank_ids']",
            },
            {
                "url": self._form_url(self.ended_partner),
                "name": "07_inactive_warning.png",
                "wait": FETCH,
                "click_btn": FETCH,
                "highlight": ".o_notification",
                "settle": 3000,
            },
            {
                "url": self._form_url(self.unknown_partner),
                "name": "08_not_found_error.png",
                "wait": FETCH,
                "click_btn": FETCH,
                "settle": 2500,
            },
            {
                "url": f"action={self.list_action.id}&view_type=list&menu_id={self.menu.id}",
                "name": "09_contacts_vat_status.png",
                "wait": ".o_list_view .o_group_header",
                "eval": OPEN_GROUPS,
                "highlight": [".o_searchview", ".o_group_header:has-text('Not registered')"],
            },
        ]

    def test_capture_usage(self):
        self.capture_screenshots(self._shots(), lang="en_US")

    def test_capture_gif(self):
        # no "Potential duplicates" banner: the example contact loses the same NIP
        self.new_partner.vat = False
        partner = self.env["res.partner"].create({"name": "New customer", "is_company": True})
        self.env.flush_all()
        self.capture_gif(
            [
                {"goto": self._form_url(partner), "wait": FETCH, "caption": "A new company contact in Poland"},
                {"caption": "Type its NIP in Tax ID", "type": NIP_ACTIVE, "into": "vat", "hold": 600},
                {"caption": "Click Fetch from GUS", "click": FETCH, "hold": 2500},
                {"caption": "Name, address, REGON, KRS and VAT status come from GUS and the white list", "hold": 2500},
            ],
            lang="en_US",
        )
