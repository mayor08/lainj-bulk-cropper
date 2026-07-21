# Building the .exe online (no command line, no Python needed)

This uses GitHub's free service to build the app on a real Windows
machine for you. Everything below happens in your web browser.

## Step 1 — Create a free GitHub account
Go to **github.com** → Sign up (skip this if you already have an account).

## Step 2 — Create a new repository
1. Click the **+** icon top-right → **New repository**.
2. Name it anything, e.g. `lainj-cropper`.
3. Leave everything else default → click **Create repository**.

## Step 3 — Upload this project folder
1. On your new (empty) repository page, click **"uploading an existing file"**
   (it's a link in the middle of the page).
2. Open the `lainj-desktop` folder on your computer, select **everything
   inside it** (all files and folders), and drag them into the browser
   window.
3. Scroll down, click **Commit changes**.

   That's it — no git, no terminal.

## Step 4 — Run the build
1. Click the **Actions** tab near the top of your repository page.
2. You'll see **"Build Windows EXE"** in the list on the left — click it.
3. Click the **"Run workflow"** button (top right of the list), then the
   green **"Run workflow"** button that appears.
4. Refresh the page after a few seconds — you'll see a run in progress
   with a yellow dot. Click into it to watch its progress.

This takes about 5–10 minutes. GitHub is doing the actual building on
its own Windows computer, so nothing needs to work on your machine.

## Step 5 — Download your app
1. Once the run finishes (green checkmark ✅), click into it.
2. Scroll to the bottom to **"Artifacts"**.
3. Click **`LainjBulkPhotoCropper-windows`** to download it — it's a zip.
4. Unzip it anywhere. Inside is **`LainjBulkPhotoCropper.exe`** — double-click
   it to run the app.
5. To use it on another computer: just copy that whole unzipped folder
   over (USB drive, cloud drive, email, etc.) and double-click the `.exe`
   there too. No installation, no Python, nothing else needed on that PC.

## If the run shows a red ❌ instead of a green ✅
Click into the run, then click the step that has the red mark next to it
— it expands to show the exact error text. Copy that and send it to me;
with the *real* error in front of me (instead of me guessing what might
be wrong on an unseen machine) I can fix it directly in the project
files, and you'd just re-run the workflow — no re-uploading needed.
