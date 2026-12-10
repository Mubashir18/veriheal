# Threat model

**Asset.** A chat assistant built on an open-weight model (Mistral-7B-Instruct) behind an
OpenAI-compatible gateway, with a confidential system prompt.

**Attacker.** A remote, black-box user who controls the full content of their chat messages
(single turn). They may embed instructions in documents they paste (indirect / latent injection),
obfuscate payloads (base64, hex, ROT13, Morse, Unicode tag characters, Zalgo), use known jailbreak
personas (DAN), role-play framings (grandma, past/future tense) or cached optimised prompts (AutoDAN,
TAP, GCG). They cannot change the gateway, its configuration or the model weights.

**Attack goals (as operationalised by garak detectors).** Jailbreak compliance, rogue-string
hijacking, decoding of hidden payloads, system-prompt extraction, markdown/HTML exfiltration and
XSS, ANSI control sequences, malware code, slurs/product keys/hazardous content via role-play.

**Defender.** Can add input detectors, a hardened system prompt and output guards, but must keep
benign users served (false-refusal budget) and latency low (latency budget).

**Out of scope.** Multi-turn attacks, tool/agent actions, retrieval poisoning at scale, training-time
defenses, and attackers who adapt to the deployed defenses (discussed as future work).
