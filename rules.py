"""OpenAI Codex generated these local conference rules for a reference app."""

import pycountry

COUNTRIES = {c.alpha_2: getattr(c, "common_name", c.name) for c in pycountry.countries}
COUNTRIES.update(
    US="United States",
    GB="United Kingdom",
    TR="Türkiye",
    KR="South Korea",
    KP="North Korea",
    TW="Taiwan",
    PS="Palestine",
    RU="Russia",
    SY="Syria",
    VN="Vietnam",
    BO="Bolivia",
    LA="Laos",
    IR="Iran",
    TZ="Tanzania",
    VE="Venezuela",
    MD="Moldova",
    CD="DR Congo",
    CG="Republic of the Congo",
)
KINDS = ("Resolution", "Amendment", "Procedural")
RULES = ("Simple majority", "Two-thirds")
PRESENT = ("present", "voting")
LABEL = {
    "present": "Present",
    "voting": "Present & voting",
    "absent": "Absent",
    "pending": "Pending",
}


def result(rule, quorum, yes, no, abstain):
    """Quorum includes abstentions. Only decisive votes enter the majority."""
    if yes + no + abstain < quorum:
        return "No quorum"
    if not (yes + no):
        return "No decision"
    passed = yes > no if rule == RULES[0] else 3 * yes >= 2 * (yes + no)
    return "Passed" if passed else "Failed"
