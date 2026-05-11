# Deploying SehaLink to Railway

This guide will walk you through deploying your SehaLink website to a permanent, live URL using [Railway.app](https://railway.app). The process is free to start and takes about 10 minutes.

---

## Step 1: Create a GitHub Repository

Railway deploys directly from a GitHub repository. You need to upload the SehaLink project files to a new repository.

1.  **Sign up** for a free account at [GitHub.com](https://github.com).
2.  On the GitHub homepage, click the **New** button to create a new repository.
3.  Name it `sehalink-website`.
4.  Make sure it is set to **Private**.
5.  Click **Create repository**.
6.  On the next page, click the **uploading an existing file** link.
7.  Unzip the `sehalink_website.zip` file I provided you. Drag and drop all the files (including `Procfile`, `runtime.txt`, etc.) into the GitHub upload window.
8.  Click **Commit changes**.

Your code is now on GitHub, ready for Railway.

---

## Step 2: Create a Railway Project

Now you will connect Railway to your GitHub repository.

1.  **Sign up** for a free account at [Railway.app](https://railway.app) using your GitHub account.
2.  Once on your dashboard, click **New Project**.
3.  Select **Deploy from GitHub repo**.
4.  Railway will ask for permission to see your repositories. Authorize it.
5.  Select your `sehalink-website` repository from the list.
6.  Click **Deploy Now**.

Railway will now start building and deploying your application. It will automatically detect the `Procfile` and `requirements.txt` and install everything needed.

---

## Step 3: Configure the Environment

After a minute, the deployment will likely fail. This is expected! We need to tell Railway about our secret key.

1.  In your Railway project dashboard, click on the **Variables** tab.
2.  Click **New Variable**.
3.  For the **Variable Name**, enter `SECRET_KEY`.
4.  For the **Value**, you can enter any long, random string. A good way to generate one is to use a password generator. For example: `your-super-secret-and-long-random-string-here`.
5.  Click **Add**.

As soon as you add the variable, Railway will automatically trigger a new deployment. This time, it should succeed!

---

## Step 4: Access Your Live Website

Once the deployment is finished (you will see a green checkmark), you can access your live website.

1.  Go to the **Settings** tab in your Railway project.
2.  Under the **Domains** section, you will see a public URL ending in `.up.railway.app`. It will look something like `sehalink-website-production-f42a.up.railway.app`.
3.  Click this link.

**Your SehaLink website is now live and permanent!** You can share this URL with anyone.

---

### How It Works

| File | Purpose for Railway |
|---|---|
| `Procfile` | Tells Railway how to start the web server (`gunicorn`). |
| `runtime.txt` | Specifies the exact Python version to use (`python-3.11.0`). |
| `requirements.txt` | Lists all the Python packages to install. |
| `db_backend.py` | The main Flask application file. Railway runs this. |
| `.gitignore` | Prevents local files like `database.db` from being uploaded to GitHub. |

### Future Updates

To update your live website, you just need to **push your changes to the GitHub repository**. Railway will automatically detect the changes and redeploy the new version for you. It's a completely automated workflow.
