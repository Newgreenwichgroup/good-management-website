# Publishing a new post

Put a draft here as a `.md` file in the format described at the top of
`scripts/build_article.py`, then run `python3 scripts/build_article.py`.
It builds the finished page, adds its card to the Insights page and its
address to the sitemap, and moves the draft into `posts/published/`.
The Good Marketing app does all of this automatically when an article is
approved for the website.
