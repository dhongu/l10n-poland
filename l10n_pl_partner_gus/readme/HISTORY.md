## 20.0.1.0.2 (2026-12-31)

**Fixed**

- The VAT status and the bank accounts are filled in again at *Fetch from GUS*. The client of the standard
  module `l10n_pl` no longer returns them, so every fetch ended with *The VAT status could not be checked on
  the white list.* The module now asks the white list of the Ministry of Finance directly.

## 20.0.1.0.1 (2026-12-13)

**Changed**

- Apps Store page (`static/description/index.html`) regenerated with the Terrabit template.
- Apps Store banner without the Odoo version (the store already shows the versions).

## 20.0.1.0.0 (2026-12-10)

**Changed**

- Migration to 20.0: the MF white-list client comes from `l10n_pl` (`l10n_pl_bank_verification`
  was merged into it); bank accounts use `account_number`; `is_company` is computed from the Tax ID,
  so the KRS field shows on any Polish contact without a parent company.

## 19.0.1.0.1 (2026-12-10)

**Added**

- Polish translation.

## 19.0.1.0.0 (2026-12-10)

**Added**

- *Fetch from GUS* on the contact: name, address, Tax ID, REGON and KRS from the GUS REGON register
  (BIR service, 1.2 reports), by NIP, REGON or KRS.
- VAT status (with its date) and missing bank accounts from the Ministry of Finance white list,
  through `l10n_pl_bank_verification`.
- GUS key and test environment in the company settings.
- The city of the list (`base_address_extended`, e.g. with `l10n_pl_zip`) chosen by postal code and name.
- Consultant sheet, usage screenshots and demo in English.
- No traceback on an unknown GUS report type or a white list answering without a result.
