#!/usr/bin/env python3
"""Rejects pairs where the surname is just the first name again.

`name_pool` redraws past these, the way it redraws past a famous pair. Three shapes,
each a shared *prefix*:

    Daniel Daniel     equal, at any length
    Daniel Daniels    one is a prefix of the other, from MIN_CONTAINED letters
    Danielle Daniels  shared stem: MIN_STEM letters, STEM_COVERAGE of the shorter

Prefix, not substring. Testing whether either name falls *anywhere* inside the other
reads as the simpler rule and also throws out 'Al Walker', 'Abraham Ha' and 'Abe
McCabe' -- 3,848 of the 6,127 pairs it catches. Do not "simplify" this to `in`.

MIN_CONTAINED = 4 keeps 'Abe Abernathy' and takes 'Adam Adams'. Raise it to 5 and 605
pairs return, 'John Johnson' among them.

Both arguments arrive folded (`blocklist.fold`) -- folding per call costs 1.50us
against 0.24us. Rejects 2,237 of 20,323,488 shipped pairs.
"""

from typing import Dict, Iterator, List, Tuple

#: Shortest name that may be rejected for being a prefix of the other.
MIN_CONTAINED = 4

#: Shortest shared prefix that counts as a shared stem.
MIN_STEM = 5

#: How much of the shorter name that stem must cover.
STEM_COVERAGE = 0.75

#: Leading letters every rejected pair shares, so a safe bucket key below.
_BUCKET = 2


def too_similar(first: str, surname: str) -> bool:
    """Whether this pair reads as the same name twice. Both names must be folded."""
    if not first or not surname:        # folded to no letters: nothing to compare
        return False
    if first == surname:
        return True

    shorter, longer = ((first, surname) if len(first) <= len(surname)
                       else (surname, first))
    if longer.startswith(shorter):
        return len(shorter) >= MIN_CONTAINED

    shared = 0
    while shared < len(shorter) and first[shared] == surname[shared]:
        shared += 1
    return shared >= MIN_STEM and shared >= STEM_COVERAGE * len(shorter)


def rejected_pairs(first_names: Dict[str, List[str]],
                   surnames: List[str]) -> Iterator[Tuple[str, int, int]]:
    """Yield each (gender, first id, surname id) rejected. Takes folded lists.

    Bucketing by the first `_BUCKET` letters tests ~50k pairs rather than all 20.3M,
    and loses none: every shape above shares at least that many leading letters.
    """
    buckets: Dict[str, List[int]] = {}
    for surname_id, surname in enumerate(surnames):
        if surname:
            buckets.setdefault(surname[:_BUCKET], []).append(surname_id)

    for gender, names in first_names.items():
        for first_id, first in enumerate(names):
            for surname_id in buckets.get(first[:_BUCKET], ()):
                if too_similar(first, surnames[surname_id]):
                    yield gender, first_id, surname_id
