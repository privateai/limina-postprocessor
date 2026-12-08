"""Limina Postprocessor - replaces DEID name placeholders with synthetic names.

Names are composed at request time from the approved US Census and Ontario name
lists in ``data/census_data/``, with famous names excluded by a prebuilt blocklist
index and self-pairings like 'Daniel Daniels' excluded by ``similarity``. There is
no name dictionary to download.

Incoming names are gendered against ``data/gender_lexicon/``, a comprehensive dataset
for recognition only, so wider recognition does not widen what can be generated.

Two usage patterns:

1. One-shot::

       import limina_postprocessor
       result = limina_postprocessor.run_postprocessor(payload)

2. Reusable, for many documents -- the name lists load once::

       processor = limina_postprocessor.DEIDPostProcessor()
       for doc in documents:
           result = processor.process_document(doc)
"""

from .processor import DEIDPostProcessor, run_postprocessor

__version__ = '0.4.0'
__all__ = ['run_postprocessor', 'DEIDPostProcessor']
