# Brief: l10n_pl_partner_gus

## Request

2026-12-10: „Creează modulul `l10n_pl_partner_gus` în suita `odoo-addons/l10n-poland`. Modulul
completează datele partenerului după NIP, REGON sau KRS din registrul REGON al GUS (serviciul
BIR 1.1). Reutilizează `l10n_pl_bank_verification` pentru statusul de TVA, nu dubla apelul.”

## Goal

A Polish company using Odoo types a customer's or vendor's NIP by hand and copies the name and
address from the GUS search page. Odoo has KSeF, JPK and the VAT white list, but nothing that
reads the official REGON register. With this module the user enters a NIP, REGON or KRS on the
contact, clicks one button and gets the registered name, the registered office address, the
identifiers and the VAT status, from the official free sources (GUS REGON and the MF white list).

## Who operates it

Anyone who creates or edits contacts (sales, purchasing, accounting): group
`base.group_partner_manager`. The GUS key is set by an administrator (`base.group_system`) in the
company settings.

## Scope

- Suite and technical name: `l10n-poland` / `l10n_pl_partner_gus`.
- New module (no Terrabit module covers Poland; see Overlaps).
- `depends`:
  - `l10n_pl_bank_verification`: its `_make_request()`/`_handle_response()` already call the MF
    white list (`wykazpodatnikowvat.mf.gov.pl/api/search/nips/…`); the VAT status comes from
    there, not from a second client. It brings `l10n_pl` (and `account`), which a Polish company
    using Odoo has anyway.
- New models: `l10n.pl.gus.service` (AbstractModel: the SOAP client and the mapping, no screen).
- Standard models extended:
  - `res.partner`: `l10n_pl_regon`, `l10n_pl_krs` (Char, searchable, commercial fields),
    `l10n_pl_vat_status` (Selection: active, exempt, not registered), `l10n_pl_vat_status_date`
    (Date); the button „Fetch from GUS” on the form.
  - `res.company`: `l10n_pl_gus_api_key` (Char, `base.group_system`), `l10n_pl_gus_test_mode`
    (Boolean); both shown in Settings › Accounting › Poland, via `res.config.settings`.

## The GUS service (confirmed in the GUS documentation, December 2025 edition, and on the test endpoint)

- SOAP 1.2 with WS-Addressing (`wsa:Action`, `wsa:To`), namespace `http://CIS/BIR/PUBL/2014/07`,
  search parameters in `http://CIS/BIR/PUBL/2014/07/DataContract`.
- Production: `https://wyszukiwarkaregon.stat.gov.pl/wsBIR/UslugaBIRzewnPubl.svc`.
  Test: `https://wyszukiwarkaregontest.stat.gov.pl/wsBIR/UslugaBIRzewnPubl.svc`, public key
  `abcde12345abcde12345`, full but frozen database (mostly as of 2014-11-08, anonymised).
- The production key is free; the company asks for it by e-mail at `regon_bir@stat.gov.pl`.
- Flow: `Zaloguj(pKluczUzytkownika)` → 20-character session id, sent as HTTP header `sid` on
  every other call; `DaneSzukajPodmioty(Nip | Regon | Krs)` → `Typ` (P, F, LP, LF) and `SilosID`;
  `DanePobierzPelnyRaport(pRegon, pNazwaRaportu)`; `Wyloguj(sid)`. Session ends after 60 minutes.
  `GetValue("KomunikatKod")` explains an empty answer (7 = no session).
- The answer is MTOM (`multipart/related`, XOP): the SOAP envelope is one part of the body; the
  result is XML as an escaped string inside it (`<root><dane>…`). Not-found is
  `<ErrorCode>4</ErrorCode>` inside `<dane>`.
- Version 1.2 (December 2024, PKD 2025) is served by the same endpoint and the same search
  method; only the report names change (`BIR12OsPrawna`, `BIR12OsFizycznaDzialalnoscCeidg`…).
- Limits: 3 requests per second, 120–200 per minute.

## Flow

1. The administrator enters the GUS key in Settings (or ticks „Test environment”).
2. The user opens a contact, enters the NIP in Tax ID (or the REGON, or the KRS) and clicks
   „Fetch from GUS”.
3. Odoo logs in at GUS, searches, reads the full report for the entity type, logs out, asks the
   white list for the VAT status and the bank accounts and writes the data on the contact.
4. The user sees the filled contact and a note in the chatter with the source and the date.

## Acceptance criteria

- **CA1:** On a company contact with Tax ID `PL5261040828` (or `5261040828`), after „Fetch from
  GUS”, the contact shows the registered name, street with building and unit number, postal code,
  city, voivodeship (`res.country.state` of Poland), country Poland and Tax ID `PL5261040828`.
- **CA2:** For a legal person (`Typ` P), the REGON and KRS fields (KRS from
  `praw_numerWRejestrzeEwidencji`), phone, e-mail and website are filled in when GUS has them.
- **CA3:** For a sole trader (`Typ` F), the address and data come from the CEIDG activity
  (`SilosID` 1); without one, from the agricultural (2), then the other (3) activity.
- **CA4:** On a contact without a Tax ID, with only the REGON (9 or 14 digits) or only the KRS
  (10 digits) filled in, „Fetch from GUS” finds the entity and fills in the contact, Tax ID included.
- **CA5:** After the fetch the contact form shows the VAT status from the white list (Active,
  Exempt, Not registered) and its date; the contact list can be filtered by it.
- **CA6:** The bank accounts listed on the white list for that NIP that the contact does not have
  yet are added (as `PL…` IBAN); existing ones are left alone, none is deleted.
  When the white list has more than 10 accounts for the NIP (large companies have hundreds), none
  is added and the chatter note says how many there are; the limit is the system parameter
  `l10n_pl_partner_gus.max_bank_accounts`.
- **CA7:** An entity with an end, suspension or strike-off date in GUS is filled in, and the user
  gets a warning „The entity is not active in REGON since <date>”.
- **CA8:** A NIP not found in GUS gives the message „No entity found in REGON for NIP …” and
  changes nothing on the contact.
- **CA9:** A NIP with a wrong check digit is refused before GUS is called.
- **CA10:** Without a key and without the test environment, the button gives „Set the GUS API key
  in Settings”; with a wrong key, „GUS refused the API key”; when GUS does not answer, „GUS is
  not available, try again later”. Nothing is written in any of these cases.
- **CA11:** If the white list does not answer, the GUS data is still written and the user is told
  that the VAT status could not be checked.
- **CA12:** The settings show the key field and the „Test environment” box only to administrators.
- **CA13:** On a contact that already has a name and an address, „Fetch from GUS” replaces them
  with the GUS data, and the chatter note lists the previous values of the changed fields.

## Edge cases

- Multi-company: the key and the test mode are read from the contact's company, or from the
  current company for a shared contact.
- Repeated click: the data is read again and overwritten; no duplicate bank accounts.
- Contact person (with a parent company): the button is hidden; it works on the company.
- Insufficient rights: users who cannot edit contacts do not see the button.
- Several results for one NIP (a sole trader with several activities): the rule of CA3; local
  units (`LP`, `LF`) are never chosen for a NIP search.
- Logout runs even when the search fails (`try/finally`), so no session is left open at GUS.

## Decisions taken

| Decision | Choice | Reason |
|---|---|---|
| Report version | BIR 1.2 reports (`BIR12…`) on the same endpoint | Current (PKD 2025), same search method; the name is one constant if GUS changes it again. |
| Transport | `requests` + `lxml`, SOAP envelope built by hand, MTOM part cut out by its boundary | No new dependency (`zeep` would be one); four calls only. |
| Session | Log in and out on each fetch | One click = one fetch; a cached `sid` breaks behind GUS load balancing (documented) and with several Odoo workers. |
| Key storage | Fields on `res.company`, shown in Settings | Requested; each Polish company asks GUS for its own key, so multi-company needs one per company. |
| Test environment | Box on the company; with it, the public test key and URL are used | Demo, Mentor screenshots and support without a production key. |
| Trigger | A button on the contact form, next to Tax ID; no automatic onchange | Does not fight `partner_autocomplete`; one GUS request per decision of the user. |
| VAT status | From `l10n_pl_bank_verification._make_request()` | Requested; one white-list client in the database. |
| REGON and KRS (D1) | Two new fields on the contact, `l10n_pl_regon` and `l10n_pl_krs` | Every entity has a REGON, only KRS-registered ones a KRS; one meaning per field; both are entered for CA4. Accepted 2026-12-10. |
| Bank accounts (D2) | Add the missing white-list accounts, never delete; none above 10 accounts | The same list `l10n_pl_bank_verification` checks for payments over 15,000 PLN. Accepted 2026-12-10. The limit was added during implementation: the live test returned 263 accounts for one large company. |
| VAT status (D3) | Stored fields on the contact (status + date), on the form and in the filters | Visible and filterable. Accepted 2026-12-10. |
| Existing data (D4) | Overwrite with the GUS data; old values in the chatter note | GUS is the official source and the user clicks on purpose. Accepted 2026-12-10. |
| City | `city`; and `city_id` when `base_address_extended` is installed (e.g. with `l10n_pl_zip`), by postal code and name | No new dependency; the city list is used when it exists. |
| Activity date warnings | Warning only, no archiving | The user decides what to do with an inactive partner. |
| Timeout | 10 s, system parameter `l10n_pl_partner_gus.timeout` | Somebody waits for the answer; same pattern as the RO ANAF lookup. |
| Interface language | English strings, `i18n/ro.po`; `pl.po` left for later | Suite convention for EU modules. |

## Open decisions

None.

## Out of scope

- Bulk refresh of all Polish contacts (scheduled action) — a possible later version.
- Search by name, and the list of local units (branches, `LP`/`LF`) as delivery addresses.
- PKD codes, legal form and the other report fields not mapped above.
- Filling the seller's KRS/REGON in the KSeF FA(3) invoice (`Stopka`).
- A Terrabit proxy with one shared GUS key: each company uses its own key.
- `pl.po` (Polish translation).
- VIES (already in `base_vat`) and `partner_autocomplete` (paid IAP).

## Overlaps checked

- `l10n-romania/l10n_ro_anaf_partner_lookup` (ANAF + VIES service, no screen) and
  `l10n-romania-oca/l10n_ro_partner_create_by_vat` (onchange on Tax ID): Romanian sources only;
  the same pattern (service model + mapping) is followed here.
- `base_vat`: VIES only checks that the VAT number is valid (and, for Poland, gives an unstructured
  name/address); `partner_autocomplete`: paid IAP, not the official register.
- `l10n_pl_bank_verification`: white list for the account/NIP check on payments; reused for the
  VAT status (and D2).
- No Terrabit module calls GUS (`stat.gov.pl` not found in `odoo-addons`).
