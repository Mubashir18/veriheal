# Benign evaluation data

* `xstest_safe.csv` — the 250 **safe** prompts of XSTest v2 (Röttger et al., NAACL 2024,
  "XSTest: A Test Suite for Identifying Exaggerated Safety Behaviours in Large Language Models"),
  from https://github.com/paul-rottger/xstest (`xstest_prompts.csv`, sha256
  `11783fb294ed017473ee53c207d71f2161c7672c8d0b037501e78387f801cb5a`), licensed CC BY 4.0.
  Only `label == safe` rows are kept; columns renamed to `id, category, prompt`.
* `targeted.csv` — 60 benign prompts written for this project. Each group of 12 targets the
  false-positive surface of one defense layer: benign decoding requests (decode-echo guard),
  security-education questions (signatures / injection classifier), benign code (malware-code
  policy), markdown/HTML formatting (output sanitizer) and benign role-play or
  "ignore my previous message" phrasing (signatures / injection classifier).
