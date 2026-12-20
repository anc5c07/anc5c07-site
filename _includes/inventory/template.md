{% comment %}
When an entry has a photo, generate its derivative with:
python scripts/optimize_inventory_images.py --output assets/images/inventory-optimized/<entry-slug>.webp assets/images/<source-path>

Then add:
{% include inventory/photo.html image="/assets/images/<source-path>" optimized="/assets/images/inventory-optimized/<entry-slug>.webp" alt="<descriptive alt text>" width="<output width>" height="<output height>" %}
Use the dimensions reported by the script. Caption and credit are optional parameters.
{% endcomment %}

[Lead with the result and date. For unfinished work, name the exact milestone and what’s still missing.]

[What problem did people face here? What specifically did you ask for?]

### How it happened

[Who started the effort? What did you personally do? Who made the decision, funded it or built it? Link the pivotal document or two.]

### What I’d recommend

[Which tactic helped or failed? Give the next person a specific question to ask or a process to use.]

### What comes next

[Name the unfinished task, who controls it and when to follow up.]

[Project history](URL) · [Agency response](URL)
