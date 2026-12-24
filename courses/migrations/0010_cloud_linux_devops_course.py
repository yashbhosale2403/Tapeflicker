"""Adds the free "Cloud, Linux & DevOps" course: 5 modules, 16 short video lessons.

It is a migration so that every copy of the site gets the course once. Staff can
then edit or delete it in the manager without it being put back.
"""
from django.db import migrations

SLUG = 'cloud-linux-devops'
VIDEOS = 'videos/courses/cloud-linux-devops'

COURSE = {
    'title': 'Cloud, Linux & DevOps',
    'instructor': 'Flick, by Tapeflicker',
    'price': 0,
    'is_free': True,
    'is_featured': True,
    'difficulty': 'Beginner',
    'description': (
        "Go from your first Linux command to a live app that tests, ships and watches itself. "
        "Flick, the Tapeflicker fox, teaches one idea at a time in 16 videos of about two minutes, "
        "so the whole path takes just over half an hour to watch. Every lesson comes with a command "
        "sheet and a small task to try yourself. The course is free and you can watch it without an account."
    ),
    'learning_outcomes': "\n".join([
        "Work in a Linux terminal: files, permissions, packages, services and logs",
        "Explain how IP addresses, DNS, ports and firewalls get a visitor to your server",
        "Log in to servers safely with SSH keys and automate jobs with Bash and cron",
        "Describe what the cloud is and choose compute, storage, network and firewall rules for a server",
        "Protect a cloud account with least privilege, MFA and budget alerts",
        "Use Git, Docker, GitHub Actions and Terraform together as one delivery pipeline",
        "Understand how Kubernetes keeps apps running and scales them",
        "Monitor an app, handle an incident calmly and finish a portfolio project",
    ]),
    'prerequisites': (
        "No experience needed. To try the tasks you need a computer with a Linux terminal: "
        "Ubuntu, WSL on Windows, or a free virtual machine. macOS works for many of them."
    ),
}

# (module title, [(video number, lesson title, description, notes)])
MODULES = [
    ('Linux foundations', [
        ('01', 'The map: Linux, cloud and DevOps',
         "Where do real apps live, and who keeps them running? See how Linux, the cloud and DevOps fit together, and the order in which you will learn them.",
         """KEY IDEAS
- Server: a computer that is always on and answers other computers.
- Linux: the system most servers run. You control it by typing.
- Cloud: servers you rent by the minute instead of buying.
- DevOps: the people who build the app and the people who run it work as one team, with small, tested, frequent changes.

COMMANDS
whoami        show which user you are
uname         show the name of the system
echo "text"   print some text

TRY IT
Open a terminal and run the three commands above. On Windows, install Ubuntu with "wsl --install" in PowerShell as administrator, then restart."""),
        ('02', 'Your first terminal commands',
         "Find out where you are, look around, move between folders, and create, copy, rename and delete files.",
         """COMMANDS
date               show the date and time
pwd                show the folder you are in
ls                 list files
ls -l              list with details
ls -la             list with details and hidden files
cd Documents       go into a folder
cd ..              go up one folder
cd ~               go to your home folder
mkdir app          make a folder
touch file.txt     make an empty file
cat file.txt       show a file
cp a.txt b.txt     copy
mv a.txt b.txt     move or rename
rm a.txt           delete (there is no recycle bin)

TIPS
- Press Tab to finish a name and the up arrow to get your last command back.
- Read an rm command twice before you press Enter.

TRY IT
Make a folder called practice, create notes.txt in it, copy it, rename the copy, then delete only the copy."""),
        ('03', 'Files, owners and permissions',
         "Learn to read rwx, what numbers like 640 mean, who root is, and why chmod 777 is almost never the answer.",
         """READING PERMISSIONS
-rw-r-----  =  owner can read and write, the group can read, others get nothing.
r = 4, w = 2, x = 1. Add them up for owner, group and others.
640 = owner 6 (4+2), group 4, others 0
600 = only the owner can read and write
755 = everyone can read and run, only the owner can change

COMMANDS
ls -l notes.txt              show owner and permissions
chmod 640 notes.txt          change permissions
sudo chown asha notes.txt    change the owner
sudo command                 run one command as root
journalctl -t sudo           see who used sudo

REMEMBER
Least privilege: give only the access that is needed. chmod 777 lets every user change the file.

TRY IT
Make secret.txt, set it to 600, and check it with ls -l. Which number would let your group read it too?"""),
        ('04', 'Packages, services and logs',
         "Install a web server, start it, make it come back after a restart, and read its log when something breaks.",
         """COMMANDS (Ubuntu and Debian)
sudo apt update                  refresh the list of packages
sudo apt install nginx           install a package
sudo apt remove nginx            remove it
systemctl status nginx           is the service running?
sudo systemctl restart nginx     restart it
sudo systemctl enable nginx      start it after every reboot
journalctl -u nginx              read its log
sudo nginx -t                    test the nginx settings before a restart
curl localhost                   ask your own web server for its page

WHEN SOMETHING BREAKS
1. Check the status. 2. Read the log. 3. Fix the line it names. 4. Restart. 5. Check again.

TRY IT
Install nginx on your practice machine, open http://localhost in a browser, then find its start message in the log."""),
    ]),
    ('Networking and servers', [
        ('05', 'IP addresses, DNS, ports and firewalls',
         "Follow a visitor from a website name to the right door on the right server, and learn to find the step that fails.",
         """KEY IDEAS
- IP address: the number of a computer on the network.
- DNS: the phone book that turns a name into an IP address.
- Port: a numbered door. 22 is SSH, 80 is HTTP, 443 is HTTPS.
- Firewall: decides which doors are open.

COMMANDS
ping example.com             does the computer answer?
dig +short example.com       which address does the name have?
ss -tln                      which ports are listening here?
curl -I https://example.com  does the website answer?
sudo ufw allow OpenSSH       open SSH first, or you lock yourself out
sudo ufw allow 443/tcp       open HTTPS
sudo ufw enable              turn the firewall on

NOTE
Some servers ignore ping on purpose, so a missing answer does not always mean the server is down.

TRY IT
Run dig and curl -I for a site you use every day. Which address and status code do you get?"""),
        ('06', 'SSH: log in to a server safely',
         "Control a computer far away, swap passwords for keys, and close the door to password guessing.",
         """COMMANDS
ssh asha@203.0.113.10             log in to a server
ssh-keygen -t ed25519             make a key pair
ssh-copy-id asha@203.0.113.10     put your public key on the server
scp site.zip asha@203.0.113.10:   copy a file to the server
exit                              leave the server

HARDEN IT, in /etc/ssh/sshd_config
PasswordAuthentication no
PermitRootLogin no
Check with "sudo sshd -t", then run "sudo systemctl restart ssh". Keep your first window open until a new login with the key works.

SHORT NAMES, in ~/.ssh/config
Host web
    HostName 203.0.113.10
    User asha
Then "ssh web" is enough.

REMEMBER
The public key may be shared. The private key never leaves your computer. Only log in to machines that are yours or that you have permission to use.

TRY IT
Make a key with a passphrase and look at the two files in ~/.ssh. Which one is safe to share?"""),
        ('07', 'Bash scripts and cron',
         "Turn commands you repeat into a script, and let the server run it at two in the morning while you sleep.",
         """BACKUP SCRIPT, backup.sh
#!/bin/bash
set -e
DAY=$(date +%F)
tar -czf site-$DAY.tar.gz site/

RUN IT
chmod +x backup.sh
./backup.sh

A LOOP
for s in web1 web2 web3; do
  ssh $s "sudo apt update"
done

CRON, edit with crontab -e
# min hour day month weekday
0 2 * * * /home/flick/backup.sh     every day at 02:00

TIP
cron starts in your home folder with few settings, so use full paths in scripts it runs. A backup only counts when you have tried to restore it.

TRY IT
Write the script for a folder of your own, run it, and unpack the result with tar -xzf somewhere else."""),
    ]),
    ('The cloud', [
        ('08', 'What the cloud really is',
         "The cloud is somebody else's computer that you rent. Learn why companies use it, what regions are, and the difference between IaaS, PaaS and SaaS.",
         """KEY IDEAS
- You pay for what you use and can grow or shrink in minutes.
- Region: an area of the world, such as Mumbai or Frankfurt.
- Availability zone: a separate site inside a region, so one power cut does not stop everything.

HOW MUCH DO YOU MANAGE?
IaaS  you rent machines and run everything on them (a virtual server)
PaaS  you bring the code, they run the servers (an app platform)
SaaS  you just use the finished product (web mail)

SHARED RESPONSIBILITY
The provider protects the buildings and the machines. You protect your data, accounts and settings.

TRY IT
List five online services you use and decide for each: IaaS, PaaS or SaaS?"""),
        ('09', 'Build your first cloud server',
         "The four parts of every cloud server: a computer, a disk, a network and a guard. Put them together, log in and serve a page.",
         """THE FOUR PARTS (AWS names in brackets)
1. Computer  CPU and memory (EC2)
2. Storage   a disk for the server (EBS), or files in a bucket (S3)
3. Network   your own private area (VPC)
4. Guard     rules for which ports are open to whom (security group)

SAFE FIRST RULES
Port 22 (SSH)    only from your own address
Port 443 (HTTPS) from everyone
Port 80 (HTTP)   from everyone, only to send visitors on to HTTPS
Databases        never open to the internet

COMMANDS
ssh ubuntu@203.0.113.25
sudo apt update
sudo apt install -y nginx

COSTS
Check the price before you start a server, and delete practice servers and their disks when you finish. Free offers change, so read the provider's current page.

TRY IT
Draw your server on paper with all four parts. Mark which ports are open and to whom."""),
        ('10', 'Keep your cloud account safe',
         "One leaked key can cost a lot of money. Use IAM, least privilege, MFA and budget alerts to protect your account.",
         """CHECKLIST FOR A NEW ACCOUNT
1. Turn on MFA for the root user, then stop using root for daily work.
2. Make a separate user or role for yourself with MFA.
3. Give each user and app only the permissions it needs.
4. Set a budget with an alert by e-mail.
5. Keep storage buckets private unless they must be public.
6. Never put keys in code. Use roles or a secrets manager.

IF A KEY LEAKS
Disable it at once, create a new one, then check the activity log and the bill. Removing it from the code is not enough: it stays in the Git history.

GOOD TO KNOW
A budget alert warns you. It does not switch things off.

TRY IT
Turn on MFA today for your e-mail and your GitHub account."""),
    ]),
    ('The DevOps toolchain', [
        ('11', 'Git and GitHub',
         "Save every version of your work, try ideas on a branch, and let a teammate check a change before it goes live.",
         """COMMANDS
git init                      start tracking a folder
git status                    what has changed?
git add login.py              choose what goes into the next save
git commit -m "Fix login"     save it with a message
git log --oneline             see the history
git switch -c new-login       make a branch and move to it
git push -u origin new-login  send the branch to GitHub

THE TEAM WAY
Branch, commit, push, pull request, review, merge.

KEEP SECRETS OUT
echo ".env" >> .gitignore     do this before the first commit

TRY IT
Make a folder with one text file, commit it, change the file on a branch, and merge the branch with git merge."""),
        ('12', 'Docker: it works on every machine',
         "Pack an app together with everything it needs, and run the same container on your laptop and on a server.",
         """KEY IDEAS
- Dockerfile: the recipe.
- Image: the packed box made from the recipe.
- Container: a running copy of an image.

DOCKERFILE
FROM python:3.13-slim
WORKDIR /app
COPY . .
RUN pip install -r requirements.txt
CMD ["python", "app.py"]

COMMANDS
docker build -t shop .             build the image
docker run -d -p 8080:80 shop      run it: port 8080 here, 80 inside
docker ps                          list running containers
docker logs NAME                   read its output
docker stop NAME                   stop it

REMEMBER
A container's own files are lost when it is removed. Keep data in a volume or a database. Never put passwords in an image.

TRY IT
Install Docker and run: docker run --rm hello-world"""),
        ('13', 'CI/CD with GitHub Actions',
         "Let a robot test every push, and ship the change only when all the tests pass.",
         """KEY IDEAS
- CI, continuous integration: every change is built and tested automatically.
- CD, continuous delivery: a tested change is ready to go live, or goes live by itself.

.github/workflows/test.yml
name: test
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - run: pip install -r req.txt
      - run: pytest

TIPS
- Spaces matter in YAML. Use two per level and no tabs.
- Put passwords and keys in the repository's Secrets, not in the file.
- Always have a quick way back to the last good version.

TRY IT
Add this file to a small Python project on GitHub, push, and open the Actions tab. Then break a test on purpose and watch it turn red."""),
        ('14', 'Terraform: servers as code',
         "Stop clicking. Write down the servers you want, read the plan, and let Terraform build them.",
         """EXAMPLE (the main lines; a real file also names a provider and an AMI, the disk image)
resource "aws_instance" "web" {
  instance_type = "t3.micro"
  tags          = { Name = "web" }
  count         = 3
}

COMMANDS
terraform init       get ready
terraform plan       show what would change
terraform apply      make the change
terraform destroy    remove everything it made

REMEMBER
- Read the plan every time, above all the number after "to destroy".
- The state file is Terraform's memory. It can hold secrets, so keep it in shared, locked, private storage and never in Git.
- Real servers cost money. Destroy practice ones when you finish.

TRY IT
Install Terraform and run init, plan and apply with a local_file resource. It writes a file on your own computer and costs nothing."""),
    ]),
    ('Running in production', [
        ('15', 'Kubernetes in two minutes',
         "What happens when a container dies at night? Kubernetes notices, replaces it, and adds more when it gets busy.",
         """KEY IDEAS
- Pod: the smallest unit, usually one container.
- Node: a machine that runs pods.
- Deployment: "keep this many copies running".
- Service: one steady address in front of changing pods.

COMMANDS
kubectl apply -f shop.yaml                       create or change
kubectl get pods                                 list pods
kubectl scale deployment/shop --replicas=10      run ten copies
kubectl rollout undo deployment/shop             go back one version

DO YOU NEED IT?
For one small app, a single server or an app platform is simpler and cheaper. Kubernetes helps when you run many services on many machines.

TRY IT
Install minikube and kubectl, run "minikube start", create a deployment, delete one of its pods and watch a new one appear."""),
        ('16', 'Monitoring, incidents and your final project',
         "Know about a problem before your users do, handle it calmly, and put the whole course together in one project.",
         """WHAT TO WATCH
Metrics (numbers over time), logs (what happened, line by line) and traces (one request from door to door).
Four signals: how slow, how busy, how many errors, how full.
Alert only when a person must act now.

DURING AN INCIDENT
1. Tell people. 2. Stop the damage, often by rolling back. 3. Find the cause. 4. Write down what you learned, without blame.

FINAL PROJECT
1. Put a small web app on GitHub.
2. Write a Dockerfile and run it on your computer.
3. Add a GitHub Actions workflow that tests every push.
4. Create a server, by hand or with Terraform, with only the ports you need.
5. Run the container there, behind HTTPS.
6. Add an uptime check that sends you an alert.
7. Write a README with a drawing of how it fits together.
Delete the server when you are done if you do not need it.

SHARE IT
Post your link in the course chat, and put the project on your CV."""),
    ]),
]

# Length of each finished video
DURATIONS = {
    '01': '01:58', '02': '02:00', '03': '02:00', '04': '02:00',
    '05': '02:00', '06': '02:00', '07': '01:57', '08': '02:00',
    '09': '02:00', '10': '01:58', '11': '01:56', '12': '01:56',
    '13': '01:56', '14': '01:55', '15': '01:54', '16': '02:00',
}


def add_course(apps, schema_editor):
    Category = apps.get_model('courses', 'Category')
    Course = apps.get_model('courses', 'Course')
    Module = apps.get_model('courses', 'Module')
    Lesson = apps.get_model('courses', 'Lesson')
    if Course.objects.filter(slug=SLUG).exists():
        return
    category = Category.objects.filter(name__iexact='Cloud & DevOps').first()
    if category is None:
        category, _ = Category.objects.get_or_create(slug='cloud-devops', defaults={'name': 'Cloud & DevOps'})
    course = Course.objects.create(slug=SLUG, category=category, **COURSE)
    for module_order, (module_title, lessons) in enumerate(MODULES, 1):
        module = Module.objects.create(course=course, title=module_title, order=module_order)
        for order, (number, title, description, notes) in enumerate(lessons, 1):
            Lesson.objects.create(
                module=module,
                title=title,
                order=order,
                hosted_video=f'{VIDEOS}/{number}.mp4',
                duration=DURATIONS[number],
                description=description,
                notes=notes,
                is_preview=True,  # anyone can watch, even without an account
                is_published=True,
            )


class Migration(migrations.Migration):

    dependencies = [
        ('courses', '0009_hosted_lesson_video'),
    ]

    operations = [
        # Going back leaves the course alone, because students may have progress in it.
        migrations.RunPython(add_course, migrations.RunPython.noop),
    ]
