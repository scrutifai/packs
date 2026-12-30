# Hugo

- New site: `hugo new site mysite`, then work inside `mysite`.
- New page: `hugo new content posts/first.md`. Set `draft: false` in the page's head, or build with `-D`.
- Build: `hugo` writes the finished site into `public/`.
- Look at it while working: `hugo server` shows the site at http://127.0.0.1:1313 and reloads on every change.
- A site needs layouts. Without a theme, write `layouts/_default/baseof.html`, `single.html` and `list.html`, and
  `layouts/index.html` for the home page.
