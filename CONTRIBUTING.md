# Contributing to Maple

Thanks for helping make Maple easier to use! Whether you're fixing a typo, writing the wiki guide you wish you'd had, or finding just the right words for a button in your language, we're glad you're here.

If this is your first contribution, the steps below will walk you through it. If you've spotted something confusing and aren't sure how to fix it, you're welcome to open an issue and tell us where you got stuck.

## Making a change

You can make your first edit entirely in your browser with a GitHub account.

1. **Find the file.** On a wiki article, choose **Show on GitHub** to open its source. For website translations, open `locales/web/` in this repository.
2. **Make your edit.** Select the pencil icon. If GitHub asks you to create a *fork*, follow the prompt. A fork is your own copy of the repository. If you're returning to an older fork, use **Sync fork** on its `main` branch before starting.
3. **Save your work.** Choose **Commit changes** and give the edit a short description, such as “Clarify the installation steps.” Save it on a new branch. If you edit several files for the same change, use that branch for all of them.
4. **Open a pull request.** Choose **Propose changes** or **Compare & pull request**, then check that the destination is `maple-software/maple-content` on `main`. A maintainer will review the changes. If they suggest an edit, you can apply it on GitHub or update the file on the same branch. The pull request updates automatically.

If you already use Git or GitHub Desktop, the usual workflow works here too. Sync your fork, create a branch from `main`, commit your edits, push the branch, and open a pull request.

## Writing wiki articles

Each article has a folder under `wiki/`. Its folder names become part of its address, so use lowercase names such as `getting-started/installation`. Put the English article in `en.md` and its translations beside it, for example `ru.md` or `ja.md`. Each parent section also needs an `en.md`. Its index is usually a good place to link a new article.

Start each edition with a title and, optionally, a short description. Put them in a YAML block between `---` lines at the top of the file. Maple displays both above the body, so use `##` for your first section heading.

```markdown
---
title: Installation
description: Download Maple and launch it for the first time.
---

Before you begin, make sure you've [registered an account](../registration).

## First launch
```

### Markdown on Maple

Wiki articles use familiar GitHub-style Markdown. If you're new to it, [GitHub's formatting guide](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax) covers the basics.

A few details are worth knowing when writing for Maple:

- Use `<kbd>Ctrl</kbd> + <kbd>S</kbd>` to show a keyboard shortcut. Most other HTML tags appear as plain text.
- Use `==highlighted text==` to highlight a phrase, or `> [!TIP]` followed by a quoted paragraph for a tip readers should notice.
- Use a `diff` code fence to color added (`+`) and removed (`-`) lines. Other fenced code blocks display without syntax highlighting.

### Links and images

Link to an article by its folder path. Maple chooses the language when someone follows the link, so leave `en.md`, `ru.md`, and the language shown in your browser's address bar out of the destination.

For example, when editing `wiki/getting-started/installation/en.md`:

| Destination | What to write |
| --- | --- |
| Registration, from anywhere in the wiki | `[Registration](/wiki/getting-started/registration)` |
| The same article, relative to this file's folder | `[Registration](../registration)` |
| A heading on this page | `[First launch](#first-launch)` |
| An image beside this file | `![Installer window](installer.png)` |
| An image shared by several articles | `![Kaede at the construction site](/wiki/shared/kaede-construction.png)` |
| A Maple website page outside the wiki | `[Store](/profile/store)` |

Relative paths start in the folder containing the Markdown file. From the parent `wiki/getting-started/en.md`, `[Installation](installation)` goes down into the child article. From Installation, `../registration` goes up one folder and across to its sibling.

Keep embedded images inside `wiki/`. Maple serves PNG, JPEG, WebP, GIF, and SVG images. For other websites, use a normal `https://` link.

### Editing the wiki home

In `wiki/en.md` and its translations, each `#` heading starts a card. The heading can be plain text or a link. Follow it with a description paragraph. The rest of the card appears beside the description on wide screens and below it on phones.

To show article links as buttons, use an unordered list with one link per item. Keep any explanation in a separate paragraph. Lists that mix links and text render as ordinary lists.

```markdown
# [Getting started](/wiki/getting-started)

Set up your account and download Maple.

- [Registration](/wiki/getting-started/registration)
- [Installation](/wiki/getting-started/installation)
```

## Translating

**Wiki articles.** Use the current English article as your reference. Translate the title, description, body, link labels, and image descriptions. Keep the instructions and facts consistent, and phrase them naturally in your language. Article paths stay the same across translations. Heading links follow the translated heading, so `#first-launch` becomes `#первый-запуск` if the Russian heading is `## Первый запуск`.

When an English article changes on `main`, existing translations that weren't updated alongside it are normally marked `outdated_translation: true`. Once you've checked the translation against the current English article and brought it up to date, remove that line.

**Website text.** Look under `locales/web/<language>/`. For example, `locales/web/en/wiki.json` contains the English text for wiki search, buttons, and notices. Keep the relevant page open on the Maple website while translating. Seeing which action a button performs, or which words surround a link, often tells you more than the JSON key alone.

Translate each value and keep its key. Preserve placeholders such as `{0}` and move them wherever they belong in the sentence. For example, `"{0} Wiki"` in English becomes `"Вики {0}"` in Russian.

## Our stance on AI

We expect wiki articles and translations to be your own work. Using AI to proofread a draft or compare a couple of phrasings is fine. Please don't submit fully AI-generated articles or one-shot translations of wiki pages or website text.

Only contribute translations into languages you know well enough to write naturally and review independently. Check your wording against the English source and, for website text, open the page where it appears. A phrase can sound perfectly fluent and still give the wrong impression about what a button does.

## Checking your work

Proofread your changes and open any external links you added. Aim to keep each file under **500 kB**. CI warns when a new or changed file exceeds **500 kB** and fails if any file exceeds **1 MB**.

GitHub runs wiki validation when you open or update a pull request. If it fails, open the check details to see the file, line, and error. Commit the fix to the same branch and GitHub will check it again.

To run the validator locally, use Python from the repository root:

```sh
python -m pip install -r .github/scripts/wiki-requirements.txt
python .github/scripts/check_wiki.py
```

The terms for contributed text, translations, and media are in the [README's license section](README.md#license).
