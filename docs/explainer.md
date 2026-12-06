# Accountability, traceability, and immutability for an agent log

This document is a mapping aid. It is not legal advice. It is not a certification, and it does not say that a system which uses this repository meets Regulation (EU) 2024/1689 or ISO/IEC 42001:2023.

It says what the decision log in this repository stores, which duties in the cited texts that storage can support, and where the storage stops. Quotations are from the sources named below. Line breaks in quotations are removed. Apostrophes are ASCII. Nothing else in a quotation is changed.

## Sources

Retrieved 6 December 2026.

1. Consolidated text of Regulation (EU) 2024/1689 of the European Parliament and of the Council of 13 June 2024 (Artificial Intelligence Act), CELEX 02024R1689-20260727, as displayed on EUR-Lex. The consolidation date in the CELEX identifier is 27 July 2026. The page states that the consolidation incorporates Regulation (EU) 2026/1744 of 8 July 2026. URL: <https://eur-lex.europa.eu/eli/reg/2024/1689/2026-07-27/eng>
2. ISO catalogue page for ISO/IEC 42001:2023, "AI management systems". URL: <https://www.iso.org/standard/81230.html>

The ISO page is a catalogue and explanatory page. It does not reproduce the standard. Annex A control statements are not on that page. This document does not assign fields to control identifiers.

## What the log stores

Each line is a decision record inside a hash chain. The record fields are fixed by `schema/decision-record.schema.json`:

- `agent.name` and optional `agent.version`, supplied by the caller
- `model_id`, supplied by the caller
- `inputs_digest` and `outputs_digest`, SHA-256 of a canonical JSON envelope
- `tool.name` and optional `tool.call_site`, or null
- `policy_ref`, or null
- `human_approver`, or null
- `timestamps.started_at` and `timestamps.completed_at`
- `outcome`, one of `allow`, `deny`, `error`, `completed`, `abstain`
- `seq` and `record_id`, assigned when the line is appended

The clear text of the inputs and outputs is not a field. A caller can put a false name, a false model id, a false policy reference, or a false approver into the record. The hash chain can show that the retained file was linked in order. It cannot show that the declarations were true.

## Three words

### Accountability

In this repository, accountability means a later reader can see the declarations the process wrote down for an instrumented call: which agent name, which model id, which tool, which policy reference, which approver string, which outcome, and the digests of the envelopes. The reader can check the chain of those lines.

That is a record of what the instrumentation was told to store. It is not a finding that the decision was correct, fair, or ethical. It is not a finding that the named person had competence, training, or authority. It is not a finding that the policy reference was followed.

### Traceability

Article 12(2), quoted below, uses traceability for the functioning of a high-risk AI system, at a level appropriate to the intended purpose, by recording events relevant to three listed aims.

The log can give a reader a time-ordered list of instrumented calls and a link from each line to the previous line. It can carry a policy reference when the caller supplies one. It does not record model activations, retrieved documents, or the unhashed inputs. It does not record calls that were not instrumented. The static inventory misses tools that the program registers only at runtime, so an inventory is not a complete map of events.

### Immutability

A record is immutable if its past bytes cannot be changed. This log is an ordinary file. The bytes can be changed by anyone who can write the path.

The hash chain is tamper-evident for a stated class of changes. `verify_log.py` reports:

- an `edit` when a stored hash does not match the canonical line, or when a later line still points at the recomputed hash of a line whose stored hash was replaced
- a `deletion` when a line's `prev_hash` is not the previous line and is not another line's hash, when `seq` jumps forward, or when `--expect-count` is higher than the number of lines
- a `reorder` when `prev_hash` equals some other line's hash, or when `seq` moves backward

The following histories leave a file that verifies on its own:

- the tail of the file is removed and the prefix is left as it was
- lines are removed or reordered and every affected hash is rewritten so the new file is a consistent chain
- the file is deleted
- the file and every copy of the tip are replaced together

`--expect-tip` and `--expect-count` compare the file with a tip or a length kept elsewhere. They make the first two of those histories visible. They do not make the file immutable. A host that can rewrite the log and the stored tip can still produce a pair that matches.

The optional `agent-audit-anchor` adapter is an interface for storing the tip outside the log file. This repository does not install that library. `LocalFakeAnchor` stores one tip in memory or in a JSON file on the same machine, so tests can exercise the interface. A tip stored on the same host as the log has the same limit as the log: whoever can write both can make them agree.

## Text relied on from Regulation (EU) 2024/1689

The quotations in this section are from the consolidated English text cited above.

Article 3, point (41):

> 'remote biometric identification system' means an AI system for the purpose of identifying natural persons, without their active involvement, typically at a distance through the comparison of a person's biometric data with the biometric data contained in a reference database;

Article 12, Record-keeping:

> 1. High-risk AI systems shall technically allow for the automatic recording of events (logs) over the lifetime of the system.
>
> 2. In order to ensure a level of traceability of the functioning of a high-risk AI system that is appropriate to the intended purpose of the system, logging capabilities shall enable the recording of events relevant for:
>
> (a) identifying situations that may result in the high-risk AI system presenting a risk within the meaning of Article 79(1) or in a substantial modification;
>
> (b) facilitating the post-market monitoring referred to in Article 72; and
>
> (c) monitoring the operation of high-risk AI systems referred to in Article 26(5).
>
> 3. For high-risk AI systems referred to in point 1 (a), of Annex III, the logging capabilities shall provide, at a minimum:
>
> (a) recording of the period of each use of the system (start date and time and end date and time of each use);
>
> (b) the reference database against which input data has been checked by the system;
>
> (c) the input data for which the search has led to a match;
>
> (d) the identification of the natural persons involved in the verification of the results, as referred to in Article 14(5).

Annex III, point 1(a), which Article 12(3) refers to:

> 1. Biometrics, in so far as their use is permitted under relevant Union or national law:
>
> (a) remote biometric identification systems.
>
> This shall not include AI systems intended to be used for biometric verification the sole purpose of which is to confirm that a specific natural person is the person he or she claims to be;

Article 14(5), the provision Article 12(3)(d) refers to:

> For high-risk AI systems referred to in point 1(a) of Annex III, the measures referred to in paragraph 3 of this Article shall be such as to ensure that, in addition, no action or decision is taken by the deployer on the basis of the identification resulting from the system unless that identification has been separately verified and confirmed by at least two natural persons with the necessary competence, training and authority.

Article 19(1), Automatically generated logs:

> Providers of high-risk AI systems shall keep the logs referred to in Article 12(1), automatically generated by their high-risk AI systems, to the extent such logs are under their control. Without prejudice to applicable Union or national law, the logs shall be kept for a period appropriate to the intended purpose of the high-risk AI system, of at least six months, unless provided otherwise in the applicable Union or national law, in particular in Union law on the protection of personal data.

Article 26(2), (5), and (6), from Obligations of deployers of high-risk AI systems:

> 2. Deployers shall assign human oversight to natural persons who have the necessary competence, training and authority, as well as the necessary support.
>
> 5. Deployers shall monitor the operation of the high-risk AI system on the basis of the instructions for use and, where relevant, inform providers in accordance with Article 72. Where deployers have reason to consider that the use of the high-risk AI system in accordance with the instructions may result in that AI system presenting a risk within the meaning of Article 79(1), they shall, without undue delay, inform the provider or distributor and the relevant market surveillance authority, and shall suspend the use of that system. Where deployers have identified a serious incident, they shall also immediately inform first the provider, and then the importer or distributor and the relevant market surveillance authorities of that incident. If the deployer is not able to reach the provider, Article 73 shall apply mutatis mutandis. This obligation shall not cover sensitive operational data of deployers of AI systems which are law enforcement authorities. [...]

The quotation of Article 26(5) is the first subparagraph. The following subparagraph, on financial institutions, is omitted.
>
> 6. Deployers of high-risk AI systems shall keep the logs automatically generated by that high-risk AI system to the extent such logs are under their control, for a period appropriate to the intended purpose of the high-risk AI system, of at least six months, unless provided otherwise in applicable Union or national law, in particular in Union law on the protection of personal data.

Article 12 applies to high-risk AI systems. This repository does not decide whether a system is high-risk. Article 12(3) applies to the systems referred to in Annex III, point 1(a). The quotation above is the annex text for that point. A refund example, a chat agent, or a general tool-using program is not brought inside Article 12(3) by using this log.

## Field mapping for Articles 12, 19, and 26

"Can support" means a deployer or provider who already has the duty could use the field as one piece of recorded material. It does not mean the field meets the duty.

| Field | Article 12 | Articles 19 and 26 |
| --- | --- | --- |
| Whole line, appended by the running process | Article 12(1) requires technical allowance for automatic recording of events over the lifetime of a high-risk system. An instrumented call writes a line without a person retyping it. Calls that are not instrumented produce no line. The lifetime of the system is longer than one file on one disk. | Article 19(1) and Article 26(6) require providers and deployers to keep the Article 12(1) logs, to the extent the logs are under their control, for a period appropriate to the intended purpose and of at least six months, unless other applicable law provides otherwise, in particular data protection law. This repository writes a path the caller chooses. It does not keep a copy for six months, and it does not apply a retention schedule. |
| `timestamps.started_at` and `timestamps.completed_at` | These are a start and an end for the instrumented call. Article 12(3)(a) requires the period of each use (start and end of each use) for Annex III point 1(a) systems. The timestamps are that period only if the operator defines one use as this call. For any other system, Article 12(3)(a) is not the requirement that applies. | A retention clock is not the same value as these timestamps. The articles state a minimum keeping period. The fields state when the call started and completed. |
| `inputs_digest` | Article 12(3)(c) requires, for Annex III point 1(a) systems, the input data for which the search led to a match. A digest is not that input data. Article 12(3)(b) requires the reference database against which input data has been checked. The schema has no field for a reference database. | No separate retention rule is stated for digests. The keeping duty is on the logs. |
| `outputs_digest` | A digest of the output envelope can show that the output bytes changed, to someone who still has the bytes or can guess them. Article 12(2) is about events relevant to risk identification, post-market monitoring, and operational monitoring. Whether this event is one of those is a judgment about the system and its purpose. The package does not make that judgment. | Same keeping duty as the rest of the line. |
| `tool` | Names the operation the caller says ran. That can be part of an event under Article 12(2) when the operator's logging policy treats the operation as relevant. | Same keeping duty as the rest of the line. |
| `agent` and `model_id` | Identify the labels the caller stored with the event. Article 12 does not list a model identifier as a minimum field. | Same keeping duty as the rest of the line. |
| `policy_ref` | A string the caller associates with the event. Article 12 does not list a policy reference as a minimum field. The string is not checked against a policy text. | Same keeping duty as the rest of the line. |
| `human_approver` | Article 12(3)(d) requires, for Annex III point 1(a) systems, identification of the natural persons involved in the verification of the results, as referred to in Article 14(5). Article 14(5) requires separate verification and confirmation by at least two natural persons with the necessary competence, training and authority. The schema has one string. One string does not identify two persons, and it does not record their competence, training, or authority. For systems outside that annex point, Article 12(3)(d) is not the requirement that applies. Article 26(2) requires deployers to assign human oversight to natural persons with competence, training, authority, and support. A string in a log is not that assignment. | Same keeping duty as the rest of the line. |
| `outcome` | A label the caller stores: `allow`, `deny`, `error`, `completed`, or `abstain`. It can be material when someone later reviews the event. It is not a determination of risk under Article 79(1), and it does not notify a provider or a market surveillance authority. | Article 26(5) requires deployers to monitor operation on the basis of the instructions for use and, where the stated conditions are met, to inform and to suspend. The outcome field does not monitor, inform, or suspend. |
| `seq`, `record_id`, and the hash link | These support checking the order of the retained lines. Article 12 does not mention a hash. A hash is a property of this implementation. | Keeping a tamper-evident file is still subject to the control and the period in Article 19(1) and Article 26(6). Evidence that a file was linked is not evidence that the only copy was kept for six months. |

Article 26(5) also describes when a deployer informs the provider or distributor and the market surveillance authority, and when the deployer suspends use. This repository does not send those notices and does not suspend a system.

Personal data can remain relevant after hashing. A digest of a low-entropy input can be tested by guessing. Article 19(1) and Article 26(6) point to Union law on the protection of personal data as law that may provide otherwise for the keeping period. This document does not interpret that law.

## ISO/IEC 42001:2023, from the public catalogue page

The ISO page states:

> ISO/IEC 42001 is an international standard that specifies requirements for establishing, implementing, maintaining, and continually improving an Artificial Intelligence Management System (AIMS) within organizations.

It lists "Traceability, transparency and reliability" among the benefits of the standard.

It states:

> An AI management system, as specified in ISO/IEC 42001, is a set of interrelated or interacting elements of an organization intended to establish policies and objectives, as well as processes to achieve those objectives, in relation to the responsible development, provision or use of AI systems.

It also states that ISO/IEC 42001 specifies the requirements and provides guidance for establishing, implementing, maintaining and continually improving an AI management system within the context of an organization. The page says the published standard has 51 pages, edition 1, published in December 2023, under ISO/IEC JTC 1/SC 42.

The page describes implementation as putting policies and procedures in place for governance of the organization in relation to AI, using the Plan, Do, Check, Act methodology. The page itself prints that methodology name with hyphens. This sentence uses commas so the repository stays free of en dashes.

The page does not publish Annex A. A mapping from these fields to numbered controls would copy or paraphrase control text this page does not contain. That mapping is not done here. A person who holds ISO/IEC 42001:2023 can compare the field list with the controls in the standard. This repository does not claim conformance to the standard.

The public themes can be set next to the log as follows.

| Public theme on the ISO page | What the log can contribute | Where it stops |
| --- | --- | --- |
| Traceability, named as a benefit | `seq` and the hash link let a reader check that a retained file is internally ordered. `tool` and `policy_ref` name the operation and the reference the caller stored. | The limits in the immutability section apply. Uninstrumented calls are absent. Digests are not the contents of the call. |
| Transparency, named as a benefit | `ACCOUNTABILITY.md` lists the inventoried sites and the fields that are written. | The inputs and outputs are stored as digests. A reader of the file learns the hash of an envelope. The hash is not the envelope. |
| Reliability, named as a benefit | The log can show that an instrumented call returned or raised, and which outcome label was stored. | The log does not measure whether the model output was reliable. |
| Policies and objectives, from the page's description of an AI management system | `policy_ref` can hold a pointer the caller chooses. | The software does not resolve the pointer and does not compare the decision with the policy. |
| Processes, from that same description | The inventory is a static list of tool definitions and call sites, with a proposed granularity for each. | The list misses tools registered only at runtime. The proposal is a heuristic. The operator chooses what to instrument. |

## What this repository will not say

- The log does not establish that a decision was correct, fair, or ethical.
- Deleting the log, or controlling the host that stores the log and any tip kept with it, removes the check this design can perform.
- A project that writes these records is not, by that fact, compliant with Regulation (EU) 2024/1689 or with ISO/IEC 42001:2023.
- This document is not legal advice and it is not a certification.
