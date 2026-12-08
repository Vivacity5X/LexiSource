"""Print PDF pages containing selected, PDF-verified provision headings."""

from __future__ import annotations

import re
from pathlib import Path

import pymupdf

TARGETS = {
    "dpdp_act": (
        "Short title and commencement", "Application of Act", "Grounds for processing personal data",
        "Notice", "Consent", "Certain legitimate uses", "General obligations of Data Fiduciary",
        "Processing of personal data of children", "Additional obligations of Significant Data Fiduciary",
        "Right to access information about personal data", "Right to correction and erasure of personal data",
        "Right of grievance redressal", "Right to nominate", "Duties of Data Principal",
        "Transfer of personal data outside India", "Exemptions", "Penalties",
    ),
    "it_act": (
        "Definitions", "Validity of contracts formed through electronic means", "Penalty for damage to computer",
        "Compensation for failure to protect data", "Punishment for sending offensive messages through communication service",
        "Punishment for identity theft", "Punishment for cheating by personation by using computer resource",
        "Power to issue directions for blocking for public access", "Protected system", "Exemption from liability of intermediary",
    ),
}


def normalize(value: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", value.casefold()).split())


def main() -> None:
    root = Path(__file__).resolve().parents[1] / "corpus" / "acts"
    for key, filename in (("dpdp_act", "dpdp act 2023.pdf"), ("it_act", "it_act_2000_updated.pdf")):
        document = pymupdf.open(root / filename)
        page_texts = [normalize(page.get_text()) for page in document]
        print(f"[{key}]")
        for target in TARGETS[key]:
            pages = [index + 1 for index, text in enumerate(page_texts) if normalize(target) in text]
            print(f"{target}\t{pages}")


if __name__ == "__main__":
    main()
