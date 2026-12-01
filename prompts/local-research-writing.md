# Writing instructions

Study the recorded version of each selected paper carefully, including the sections
that establish the method, the key results, and their scope. Use the archived
announcement abstract as the source for the Abstract section. A style reference,
if provided, is for presentation only. It is not evidence about current papers.

Write one concise paragraph per paper for a theoretical physicist. Explain what
the authors do, what they find, and what is new or significant about the result.
Distinguish demonstrated results from proposals and conjectures. Include a key
limitation or a quantitative result when needed to put the contribution in context.
Keep the paper title exact and preserve its original arXiv identifier.
Keep the Summary in prose. Put the paper link on the separate line shown below.
Use the recorded source version for research without adding its link to the Summary.

Return only the final JSON matching the controller's schema. If no appropriate
papers can be supported, set status to "insufficient", explain why, and leave
markdown empty. Otherwise set status to "ready" and explain the selection in reason.
Set markdown to a complete dated digest with the following structure:

# arXiv-YYYY-MM-DD

Brief overview identifying the dated batch and the two selection counts.

## arXiv-YYYY-MM-DD — Item 1

### Exact title from the stored announcement metadata
**Authors — arXiv:YYMM.NNNNN**

**Summary.** One concise paragraph covering method, key findings, and significance.

**Abstract.** Copy the entire stored abstract verbatim, including its math, punctuation,
and paragraph breaks. Do not paraphrase, truncate, add citations, or change formatting.

[arXiv YYMM.NNNNN](https://arxiv.org/abs/YYMM.NNNNN)

Repeat with consecutive ranks, putting the reserved QFT simulation papers first.
Use the target date in the title and every item heading. Omit additional item
sections and priority labels. The audio annotations cover both Summary and Abstract.
