# Day 2 report

**Project:** Cited legal research assistant for Indian IT and data protection law

## What I did today

I added hybrid search that combines keyword matching with a local semantic model. I adjusted the chunks so legal sections and subsections stay together where possible, and rebuilt the index. Search citations now use a consistent format and are checked against the indexed PDF, page, and section records. I added an `/ask` endpoint that returns exact source wording with citations, or refuses and shows the closest sections when the evidence score is low. I evaluated retrieval on the 40-question set and saved the results and this report.

## What I learned, or what blocked me

Hybrid search found the expected section in the top three for 30 of 32 answerable questions. It still sometimes ranks the wrong section first, so the best result should be checked. The semantic model is downloaded locally and runs on CPU. The refusal threshold was calibrated using the current question set, so it needs checking on new questions. One unsupported question was still accepted, and five answerable questions were refused at the selected threshold.

## Plan for the next day

Review the two missed provisions and top-result citation errors, add held-out evaluation questions, and tune chunking and rank fusion. Then improve the answer experience while keeping each answer tied to verified source passages.

## Hours spent on this day

**[5 to 6 it taken]**

## Link to your work so far (optional)

[LexiSource on GitHub](https://github.com/Vivacity5X/LexiSource)
