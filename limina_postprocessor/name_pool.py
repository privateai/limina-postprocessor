#!/usr/bin/env python3
"""Synthetic name source: US Census and Ontario name lists, paired at request time.

A name is composed per request from ``data/census_data/``: one first name from the
pool matching the target gender, one surname. The blocklist holds
5,194,418 pairs in all.

Pairing two names from lists already in memory takes ~1.2us, and a whole
replacement ~6.9us. This approach stays flat at ~103 MB RAM.

Pre-computing only pays off when looking the answer up is cheaper than working it
out. Here, working it out is the cheap part.
"""

import os
import random
import time
from pathlib import Path
from typing import Optional, Tuple

from .blocklist import DEFAULT_INDEX, Blocklist, fold
from .census_data import GENDERS, load_first_names, load_surnames
from .similarity import rejected_pairs, too_similar


def new_seed() -> int:
    """Return a seed derived from the current time, mixed with OS entropy.

    The timestamp makes a run identifiable; the entropy makes it safe. A clock alone
    is not enough -- 40 processes started together from ``int(time.time())`` all got
    the same seed and produced identical names.
    """
    return time.time_ns() ^ int.from_bytes(os.urandom(8), 'big')


class NamePool:
    """Draws synthetic names from the census lists, skipping blocked pairs.

    Each pool builds its own random number generator instead of using the one the
    ``random`` module shares with the whole program. That keeps the two sides from
    interfering: drawing names cannot change the numbers the caller's own ``random``
    calls return, and the caller calling ``random.seed()`` cannot change which names
    come out. Without that isolation, ``seed`` would not reliably reproduce a run.
    """

    def __init__(self, census_data_dir: str, seed: Optional[int] = None,
                 blocklist_index: Optional[str] = None):
        """Load the name lists and the blocklist index.

        Pass `seed` to get the same names a previous run produced. Leave it out and
        the pool picks its own from the clock, so every run differs; either way
        `self.seed` reports which one is in use.

        `blocklist_index` defaults to the index shipped in `data/`. Pass '' to run
        without blocking, which lets famous names through.

        Both lists are folded once here so the draw never folds; see `similarity`.
        """
        self.first_names = load_first_names(census_data_dir)
        self.surnames = load_surnames(census_data_dir)
        self.seed = new_seed() if seed is None else seed
        self._random = random.Random(self.seed)
        self.blocklist = self._load_blocklist(blocklist_index)
        self._folded_firsts = {gender: [fold(name) for name in names]
                               for gender, names in self.first_names.items()}
        self._folded_surnames = [fold(name) for name in self.surnames]

    def _load_blocklist(self, index_path: Optional[str]) -> Blocklist:
        if index_path == '':
            return Blocklist.empty()
        path = Path(index_path or DEFAULT_INDEX)
        if not path.exists():
            raise FileNotFoundError(
                f"blocklist index not found: {path}. It ships with the package, so "
                f"this install is incomplete -- reinstall it, or pass "
                f"blocklist_index='' to run without the famous-name check."
            )
        return Blocklist.load(str(path), self.first_names, self.surnames)

    @property
    def size(self) -> int:
        """Distinct full names reachable, after blocking and similarity rejection.

        The two overlap -- 'Hank Williams' is both -- so rejected pairs count only
        where the blocklist has not already taken them.
        """
        combinations = (sum(len(n) for n in self.first_names.values())
                        * len(self.surnames))
        also_rejected = sum(
            1 for gender, first_id, surname_id
            in rejected_pairs(self._folded_firsts, self._folded_surnames)
            if not self.blocklist.blocks(gender, first_id, surname_id))
        return combinations - self.blocklist.applicable - also_rejected

    def coin_flip(self) -> str:
        """Pick a gender, for entities whose gender could not be determined."""
        return self._random.choice(GENDERS)

    def full_name(self, gender: str) -> Tuple[str, str]:
        """Draw a (first name, surname) pair for `gender`, redrawing if rejected.

        Drawing by position rather than with `random.choice` is what makes both
        checks possible -- they are keyed on positions, not strings. 7.8% of pairs
        are blocked as famous and a further 0.011% rejected as the same name twice,
        so the loop occasionally runs twice and rarely more.

        The halves are returned separately so callers never re-split a joined name,
        which would truncate the six census first names containing a space.
        """
        firsts = self.first_names[gender]
        folded_firsts = self._folded_firsts[gender]
        folded_surnames = self._folded_surnames
        while True:
            first_id = self._random.randrange(len(firsts))
            surname_id = self._random.randrange(len(self.surnames))
            if self.blocklist.blocks(gender, first_id, surname_id):
                continue
            # No tier of the rule reaches a pair differing at letter 0, so this
            # settles 94.6% of draws without the call. Sliced, not indexed, so a
            # name folding to '' cannot raise.
            first_folded = folded_firsts[first_id]
            surname_folded = folded_surnames[surname_id]
            if (first_folded[:1] != surname_folded[:1]
                    or not too_similar(first_folded, surname_folded)):
                return firsts[first_id], self.surnames[surname_id]
