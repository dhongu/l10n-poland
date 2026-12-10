# ©  2026 Terrabit
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

import re

from markupsafe import Markup
from stdnum.pl import nip as stdnum_nip
from stdnum.pl import regon as stdnum_regon

from odoo import api, fields, models
from odoo.exceptions import UserError

KRS_LENGTH = 10
# Large companies have hundreds of accounts on the white list: above this, none is added
MAX_BANK_ACCOUNTS = 10


class ResPartner(models.Model):
    _inherit = "res.partner"

    l10n_pl_regon = fields.Char(
        string="REGON", index="btree_not_null", help="Statistical number of the entity in the GUS REGON register."
    )
    l10n_pl_krs = fields.Char(
        string="KRS", index="btree_not_null", help="Number in the National Court Register (Krajowy Rejestr Sądowy)."
    )
    l10n_pl_vat_status = fields.Selection(
        [("active", "Active"), ("exempt", "Exempt"), ("not_registered", "Not registered")],
        string="VAT Status (PL)",
        help="Status of the partner on the VAT white list of the Polish Ministry of Finance, on the date shown.",
    )
    l10n_pl_vat_status_date = fields.Date(string="VAT Status Date")

    @api.model
    def _commercial_fields(self):
        return super()._commercial_fields() + [
            "l10n_pl_regon",
            "l10n_pl_krs",
            "l10n_pl_vat_status",
            "l10n_pl_vat_status_date",
        ]

    def _l10n_pl_gus_criteria(self):
        """``{"nip"|"regon"|"krs": value}`` from the Tax ID, else the REGON, else the KRS"""
        vat = re.sub(r"[\s.\-]", "", self.vat or "").upper().removeprefix("PL")
        if vat.isdigit():
            if not stdnum_nip.is_valid(vat):
                raise UserError(self.env._("The NIP %s is not valid.", vat))
            return {"nip": vat}
        regon = re.sub(r"\D", "", self.l10n_pl_regon or "")
        if regon:
            if not stdnum_regon.is_valid(regon):
                raise UserError(self.env._("The REGON %s is not valid.", regon))
            return {"regon": regon}
        krs = re.sub(r"\D", "", self.l10n_pl_krs or "")
        if krs:
            if len(krs) > KRS_LENGTH:
                raise UserError(self.env._("The KRS %s is not valid.", krs))
            return {"krs": krs.zfill(KRS_LENGTH)}
        raise UserError(self.env._("Enter the NIP (Tax ID), the REGON or the KRS of the company."))

    def action_l10n_pl_fetch_gus(self):
        self.ensure_one()
        service = self.env["l10n.pl.gus.service"]
        criteria = self._l10n_pl_gus_criteria()
        found = service.lookup(self.company_id or self.env.company, **criteria)
        if not found:
            label, value = next(iter(criteria.items()))
            raise UserError(
                self.env._("No entity found in REGON for %(label)s %(value)s.", label=label.upper(), value=value)
            )
        values = service.prepare_partner_values(found)
        warnings = []
        white = None
        if nip := (values.get("vat") or "").removeprefix("PL"):
            white = service.white_list(nip)
            if white is None:
                warnings.append(self.env._("The VAT status could not be checked on the white list."))
            else:
                values["l10n_pl_vat_status"] = white["status"]
                values["l10n_pl_vat_status_date"] = fields.Date.context_today(self)
        changes = service.changes_note(self, values)
        self.write(values)
        accounts = white["accounts"] if white else []
        added = self._l10n_pl_add_bank_accounts(accounts)
        if inactive := service.inactive_since(found):
            warnings.insert(0, self.env._("The entity is not active in REGON since %s.", inactive))
        notes = list(warnings)
        if len(accounts) > self._l10n_pl_max_bank_accounts():
            notes.append(
                self.env._("The white list has %s bank accounts for this NIP; they were not added.", len(accounts))
            )
        self._l10n_pl_post_gus_note(found, changes, added, notes)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "type": "warning" if warnings else "success",
                "title": self.env._("Data fetched from GUS"),
                "message": " ".join(warnings) or self.env._("The contact was filled in from the REGON register."),
                "sticky": bool(warnings),
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    def _l10n_pl_max_bank_accounts(self):
        get_param = self.env["ir.config_parameter"].sudo().get_param
        return int(get_param("l10n_pl_partner_gus.max_bank_accounts", MAX_BANK_ACCOUNTS))

    def _l10n_pl_add_bank_accounts(self, account_numbers):
        """Add the white-list accounts the partner does not have; never delete one"""
        if len(account_numbers) > self._l10n_pl_max_bank_accounts():
            return self.env["res.partner.bank"]
        existing = {re.sub(r"\W", "", acc).upper().removeprefix("PL") for acc in self.bank_ids.mapped("acc_number")}
        new = [number for number in account_numbers if number not in existing]
        if not new:
            return self.env["res.partner.bank"]
        return self.env["res.partner.bank"].create(
            [{"partner_id": self.id, "acc_number": f"PL{number}"} for number in dict.fromkeys(new)]
        )

    def _l10n_pl_post_gus_note(self, found, changes, banks, warnings):
        body = Markup("<p>%s</p>") % self.env._(
            "Data fetched from GUS REGON (%(report)s, REGON %(regon)s).",
            report=found["report_name"],
            regon=found["entity"].get("Regon", ""),
        )
        if changes:
            body += Markup("<p>%s</p><ul>%s</ul>") % (self.env._("Previous values:"), changes)
        if banks:
            body += Markup("<p>%s %s</p>") % (
                self.env._("Bank accounts added from the white list:"),
                ", ".join(banks.mapped("acc_number")),
            )
        for warning in warnings:
            body += Markup("<p>%s</p>") % warning
        self.message_post(body=body)
