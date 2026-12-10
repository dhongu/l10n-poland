Fills in a Polish contact from its NIP, REGON or KRS, with the data of the official REGON register
of the Polish statistics office (GUS, BIR service) and the VAT white list of the Ministry of
Finance.

- **One button on the contact**: *Fetch from GUS*, under the Tax ID. It searches by the NIP, or by
  the REGON (9 or 14 digits) or the KRS when the contact has no NIP. The NIP and REGON check digits
  are verified before GUS is asked.
- **Registered data**: name, street with building and unit number, postal code, post town,
  voivodeship, country (and the city of the list when the cities of Poland are installed, e.g.
  with `l10n_pl_zip`), Tax ID (`PL…`), REGON and, for companies in the National Court Register, the
  KRS number; phone, e-mail and website when GUS has them.
- **Companies and sole traders**: a sole trader is filled in from the CEIDG activity, else the
  agricultural or the other one; a locality without streets is written as *locality number*, with
  the post town as the city.
- **VAT status from the white list**: Active, Exempt or Not registered, with its date, on the form
  and in the contact filters. The call goes through the white-list client of the standard module
  *Poland - Bank Account Verification*, not a second one.
- **Bank accounts**: the accounts of the white list that the contact does not have yet are added,
  so they are ready for the white-list check of payments over 15,000 PLN; none is deleted. A company
  with more than 10 accounts on the list gets none (the limit is configurable).
- **Clear answers**: an inactive entity (ended, struck off, bankrupt) is filled in with a warning;
  an unknown NIP, a refused key or an unavailable service change nothing and say why.
- **Traceability**: each fetch posts a note in the chatter with the report used and the previous
  values of the replaced fields.

The GUS key is free: each company asks for it at `regon_bir@stat.gov.pl` and enters it in
Settings. A test environment with a public key is available for trials.
