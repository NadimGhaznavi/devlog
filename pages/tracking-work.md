---
title: "Tracking work"
layout: single
lang: en
locale: en-US
language_name: English
translation_key: devlog-tracking-work
---

Run these commands inside a GitHub repository checkout. DevLog identifies the
project from its `origin` remote.

```bash
dl status                    # show running and paused tasks from any directory
dl start                     # start or resume this repository's task
dl pause                     # pause it
dl close "Verified the rollout"  # keep the description and time without a commit
dl cancel                    # delete its running or paused task and tracked time
dl commit "Describe changes" # commit, complete the task and push
dl merge topic "Merge topic" # complete the task with a local merge commit instead
```

Only one task runs at a time. Switching repositories with `dl start` pauses the
previous task. Returning to a paused repository resumes its unfinished task;
paused time is excluded from reports. After completing a task, `dl start` creates a new
task for that repository.

Use `dl close` for work that needs no commit or merge. It completes the
current repository's running or paused task. All active time stays in
reports. Closing a paused task leaves any other running timer alone.
Your staged changes, working files and Git history stay unchanged.
Supply a nonblank description of up to 16,384 UTF-8 bytes. Quote it as one
argument. The daily report, project history and task details show the text.
Omitting the description or sending invalid text leaves the task unchanged.
Upgrade both client and server to 2.1.2 or later before using this command.
Tasks closed by older versions retain their original times and status.

Use `dl cancel` to discard this repository's unfinished task, whether running
or paused, and remove all its tracked time from reports. It preserves completed
tasks and leaves any task running in another repository alone. It does not
change Git commits, staged changes or working files. If there is no unfinished
task, it reports an error. Run `dl start` to create a new task after cancellation.
The client and server must both support `cancel`.

`dl status` shows any paused tasks below the running-task status, one per line
and indented, ordered by repository:

```text
Repository (devlog): Task #17 running for 02:35 (HH:MM)
Paused tasks:
  Repository (mycount): Task #12 paused
  Repository (other): Task #4 paused
```

The paused list also appears when no task is running. It is omitted when there
are no paused tasks.

## Finishing with a commit or merge

`dl commit` stages the repository's changes, creates a commit, records the
completed task and pushes.

`dl merge <branch> "<message>"` merges the named branch into the current branch
without pushing. It uses `--no-ff` so that even a fast-forwardable branch gets
a merge commit with your message. DevLog closes the task against that commit.
If the branch is already merged, Git fails, or there are conflicts, the task
stays open. For a conflict, either abort with `git merge --abort`, or resolve
it, finish the merge with Git, and record the resulting merge commit as below.

If Git created a commit but DevLog couldn't confirm recording it, use its full SHA:

```bash
dl commit --record FULL_COMMIT_SHA
```

This records the existing commit without committing or pushing again. Resolve
push failures with ordinary Git.

## Releases

```bash
dl publish                   # run this repository's release script
dl releases sync             # record existing local release tags
dl releases sync --dry-run   # inspect local tags without contacting the server
```

`dl publish` runs the repository's existing release script. After a successful
release, it records newly discovered version tags in DevLog. If recording fails,
use `dl releases sync` to recover without publishing again.

Release synchronization reads local Git tags; it does not fetch from the remote.
Releases appear alongside tasks in reports and do not add tracked time.

---

[Documentation index]({{ site.baseurl }}{% link index.md %})
