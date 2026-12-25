"""Adds the free cybersecurity course: 6 modules, 21 video lessons with full notes.

Like 0010 it is a migration, so every copy of the site gets the course once. Staff can
then edit or delete it in the manager without it being put back.
"""
from django.db import migrations

SLUG = 'cybersecurity'
VIDEOS = 'videos/courses/cybersecurity'

COURSE = {
    'title': 'Cybersecurity Roadmap: Beginner to Advanced in 4 Hours',
    'instructor': 'Flick, by Tapeflicker',
    'price': 0,
    'is_free': True,
    'is_featured': True,
    'difficulty': 'Beginner',
    'description': (
        "Learn how attacks work, so that you can stop them. Flick, the Tapeflicker fox, teaches one idea at a time "
        "in 21 short videos. Each lesson has full notes and a practice task, and most of the four hours is you "
        "practising on your own computer and in free, legal labs. Web security gets the most time, because that is "
        "what a developer needs most. Four hours will not make you an advanced professional, but it gives you a solid "
        "foundation, real hands-on practice and a first look at the advanced topics. The course is free and you can "
        "watch it without an account."
    ),
    'learning_outcomes': "\n".join([
        "Explain threats, vulnerabilities and risk, and what the law allows you to test",
        "Follow a web request through DNS, TCP and HTTP, and spot an exposed port",
        "Use the Linux commands, permissions and logs that security work needs",
        "Choose the right tool: encoding, encryption or hashing, and store passwords safely",
        "Find and fix SQL injection, XSS, CSRF and broken access control",
        "Scan your own machine with Nmap and test requests with Burp Suite",
        "Model threats with STRIDE, read logs and respond to an incident",
        "Review your own project and write up a finding like a professional",
    ]),
    'prerequisites': (
        "No security experience needed. It helps if you have built a small website or app. Before you start: make a free "
        "PortSwigger Web Security Academy account, install Nmap and Burp Suite Community Edition, and have a Linux "
        "terminal ready (WSL on Windows). Practise only on your own systems and in official labs."
    ),
}

# (module title, [(video number, lesson title, description, notes)])
MODULES = [
    ('Security foundations', [
        ('01', 'Core ideas: what security protects',
         "The three goals of security, the four words everybody mixes up, and the two rules that stop most trouble.",
         """HOW TO USE THIS COURSE
Watch the short video, read the notes, then do the practice task. The practice is where you really learn.
- Day one: modules 1 to 3, about 1 hour 45 minutes.
- Day two: modules 4 to 6, about 2 hours 15 minutes.
- Take a 5 to 10 minute break after each module.
- Stuck on a lab for more than five minutes? Read the solution, then do the lab again without it.
- Only test your own systems and official practice labs.
Time for this lesson: 10 minutes.

THE THREE GOALS (CIA)
- Confidentiality: only the right people can read the data. Broken when a stranger sees your bank balance.
- Integrity: nobody can change the data without being allowed to, or without being noticed. Broken when a price or a grade is secretly edited.
- Availability: the system works when people need it. Broken when a site is flooded and goes down.
Every attack in this course breaks at least one of these. When you read about a hack in the news, ask which one.

FOUR WORDS PEOPLE MIX UP
- Vulnerability: a weakness, such as a login page with no limit on guesses.
- Threat: someone or something that could cause harm, such as a criminal who tries stolen passwords. A flood or a power cut is a threat too.
- Exploit: the method that uses the weakness, such as a script that tries thousands of passwords.
- Risk: how likely the harm is, combined with how bad it would be.
The same weakness can be a small risk in one place and a huge risk in another. That is why teams fix the biggest risks first, not simply the newest problem.

TWO RULES TO KEEP
Least privilege: every person, program and key gets only the access it needs, for as long as it needs it. A blog that only reads articles should not have a database user that can delete tables.
Defence in depth: use several layers, because every layer can fail. For an online shop that could be: a firewall, then login with MFA, then permission checks, then encrypted backups.

COMMON MISTAKE
Thinking "nobody would attack my small site". Most attacks are automatic. Robots try every address on the internet and do not care who owns it.

PRACTICE
Write down three things an attacker would want from a shopping site. For each one, note which goal it breaks (C, I or A) and one layer of defence.
One possible answer: customer addresses (confidentiality, permission checks), prices (integrity, check prices on the server), the site itself during a sale (availability, traffic protection).

CHECK YOURSELF
1. A student changes their own mark in the school system. Which goal is broken? Integrity.
2. An old plugin has a known hole. Is that a threat or a vulnerability? A vulnerability."""),
        ('02', 'Attackers and common attacks',
         "Who attacks, what they want, the attacks you will meet most, and how to spot a phishing mail.",
         """Time for this lesson: 10 minutes.

WHO ATTACKS
- Criminals want money. They are the most common, and they choose easy targets.
- Insiders already have access: an angry employee, or a careless one.
- State groups have time, skill and budget. They look for secrets and influence.
Knowing who might attack you helps you decide how much defence is enough.

ATTACKS YOU SHOULD KNOW
- Phishing: a fake message that makes you click, pay or type a password.
- Malware: any software made to do harm, such as spyware or a trojan.
- Ransomware: malware that locks your files and asks for money. Many groups also steal a copy first.
- Denial of service (DoS): so much traffic that real visitors cannot get in. When it comes from many machines at once it is called DDoS.
- Password attacks: guessing many passwords, or trying passwords that leaked from another site. The second one is called credential stuffing, and it works because people reuse passwords.

HOW A BIG ATTACK HAPPENS
1. Research: the attacker collects names, email addresses and technology from public pages.
2. Entry: one click, one weak password or one unpatched server.
3. More access: from the first machine to others, and from a normal account to an admin account.
4. Damage: data is stolen, locked or deleted.
Every step is a chance to stop it. Training helps at step 2, least privilege at step 3, backups at step 4.

WARNING SIGNS OF PHISHING
- The name looks right, but the address does not.
- It rushes you: "within 20 minutes", "last warning".
- It asks for a password, a code or a payment.
- The link text and the real link are different. On a computer, hold the mouse over the link to see where it goes, without clicking.
- An attachment you did not expect.
Good spelling proves nothing any more. When in doubt, do not use the link in the mail. Open the official app or type the address yourself.

IF YOU DID CLICK
Change the password on the real site, turn on MFA, and tell your bank or your IT team at once. Fast is better than embarrassed.

PRACTICE
Open your spam folder and pick one mail. Without clicking anything, find at least three warning signs from the list. Do not download attachments and do not reply.

CHECK YOURSELF
1. Why does one leaked password open many accounts? Because people use it more than once.
2. Which defence helps most against ransomware after it has run? A backup that is kept separately and has been tested."""),
        ('03', 'Law and ethics: permission first',
         "The line between a security tester and a criminal: written permission, scope and responsible disclosure.",
         """Time for this lesson: 10 minutes.

THE RULE
Never test a system unless you own it, or the owner has agreed in writing before you start. Good intentions do not replace permission.

WHAT WRITTEN PERMISSION SHOULD SAY
- Who gives it, and that they are allowed to give it.
- The scope: exactly which sites, apps or addresses you may test.
- What is forbidden, such as flooding the server or reading customer data.
- The dates and times.
- Who to call if something breaks or you find something serious.

THE LAW IN INDIA
The Information Technology Act, 2000 is the main law.
- Section 43 lists acts done without the permission of the owner or the person in charge. They include accessing a computer, copying data, adding a virus, causing damage and blocking people who should have access. The person who does it can be made to pay for the damage.
- Section 66 covers the same acts when they are done dishonestly or fraudulently. The punishment can be up to three years in prison, a fine of up to five lakh rupees, or both.
Other laws can apply too, and other countries have their own. This is a simple summary, not legal advice. Read the current text on the official India Code website, and ask a lawyer when it matters.

BUG BOUNTY PROGRAMS
Some companies invite the public to look for problems and may pay for useful reports. The invitation is only valid inside the program's rules. Read these parts first:
- In scope: what you may test.
- Out of scope: what you must leave alone.
- Forbidden methods: often denial of service, tricking employees and automatic scanners.
- Safe harbour: what the company promises if you follow the rules.

RESPONSIBLE DISCLOSURE
1. Stop as soon as you have enough to show the problem. Do not look at more data.
2. Report it privately. Many sites publish a contact at /.well-known/security.txt
3. Explain the steps clearly, so that they can see it themselves.
4. Give them reasonable time to fix it before you say anything in public.
5. Never ask for money in return for silence. That is blackmail.

PRACTICE
Open one public bug bounty program and read only its rules. Write down one thing that is in scope and one thing that is forbidden. Do not test anything.

CHECK YOURSELF
1. The scope says shop.example. May you test mail.shop.example? No, not unless the scope lists it. Ask first.
2. A friend says "sure, hack my company". Enough? No. It must come in writing from someone who is allowed to decide."""),
    ]),
    ('Networking and Linux', [
        ('04', 'How a web request travels',
         "Follow one click through DNS, TCP and HTTP, and see which parts of a request a visitor can change.",
         """Time for this lesson: 15 minutes.

THE JOURNEY
1. You type shop.example. The browser asks DNS for its IP address.
2. The browser opens a TCP connection to that address.
3. For https, both sides agree on encryption (TLS, lesson 8).
4. The browser sends an HTTP request.
5. The server sends back a status code, headers and the page.

THE PARTS
- IP address: the number that finds a machine, such as 203.0.113.10.
- DNS: turns a name into an IP address.
- TCP: reliable. It numbers the pieces and sends lost ones again. Used for web pages and mail.
- UDP: fast, with no waiting and no promise. Used for calls, games and most DNS questions. The newest version of HTTP (HTTP/3) also runs on top of UDP.

THE TCP HANDSHAKE
    laptop  -> server   SYN        "can we talk?"
    server  -> laptop   SYN-ACK    "yes, I hear you"
    laptop  -> server   ACK        "good, let's start"

WHAT A REQUEST LOOKS LIKE
    POST /login HTTP/1.1
    Host: shop.example
    Content-Type: application/x-www-form-urlencoded
    Cookie: theme=dark

    user=asha&password=example
- Method: GET asks for something. POST sends something. PUT and PATCH change, DELETE removes.
- Path: which page or resource you want.
- Headers: extra notes, such as the language or the browser.
- Cookie: a small value that the site asked your browser to keep. After login it usually holds your session, so it must stay secret.
- Body: the data you send.

STATUS CODES
    200   OK
    301   moved for good
    302   go to another page
    400   the request makes no sense
    401   you are not logged in
    403   you are not allowed
    404   not found
    429   too many requests
    500   the server made a mistake

WHY THIS MATTERS FOR SECURITY
A visitor controls the whole request: the path, the headers, the cookies and the body. Hidden form fields and disabled buttons do not protect anything. The server has to check everything again.

PRACTICE
1. Press F12 in your browser and open the Network tab.
2. Load a website and click the first line in the list.
3. Find the method, the status code, one request header and one response header.
4. Look for a Set-Cookie header. What do you think the cookie is for?

CHECK YOURSELF
1. What is the difference between 401 and 403? 401 means "log in first". 403 means "I know the request, but you may not have this".
2. Which protocol asks for a lost piece again? TCP."""),
        ('05', 'Ports and network protection',
         "Five port numbers to know, why a database must never face the internet, and how firewalls, VPNs and segments help.",
         """Time for this lesson: 10 minutes.

WHAT A PORT IS
An IP address finds the computer. A port number, from 1 to 65535, finds the program on it. A port is open when a program is listening there.

PORTS WORTH KNOWING
    22     SSH      remote control of servers
    53     DNS      names to addresses
    80     HTTP     web without encryption
    443    HTTPS    web with encryption
    3306   MySQL    database
    5432   Postgres database

WHY AN EXPOSED DATABASE IS DANGEROUS
Robots scan the whole internet all the time. When they find a database port, they try common passwords and known holes. One success gives them all your data, without ever touching your website. A database should accept connections only from the app that needs it.

THE DEFENCES
- Firewall: decides which connections may pass. Best rule: block everything, then allow only what you need.
- VPN: an encrypted tunnel into a private network. You prove who you are before you can reach anything inside.
- Segmentation: split the network into parts, such as guests, office and servers. If one part is broken into, the others are still closed.
- Binding: let a program listen only on 127.0.0.1 when nobody else needs it.

A SIMPLE FIREWALL ON UBUNTU
    sudo ufw default deny incoming
    sudo ufw allow 443/tcp
    sudo ufw allow 80/tcp
    sudo ufw allow from 203.0.113.7 to any port 22 proto tcp
    sudo ufw enable
    sudo ufw status
Careful on a remote server: allow your own SSH access before you enable the firewall, or you lock yourself out.

HOW TO READ ss
    ss -tuln
-t shows TCP, -u shows UDP, -l shows only listening ports, -n shows numbers instead of names.
    127.0.0.1:5432    only this computer can connect
    0.0.0.0:22        reachable from every network this computer is on
    [::]:443          the same, for IPv6
Add sudo and -p (sudo ss -tulpn) to see which program it is. A firewall may still block a port that listens on 0.0.0.0.

PRACTICE
Run ss -tuln in your Linux terminal. For each line, write down the port, who can reach it and which program you think it is. Look up any port you do not know.

CHECK YOURSELF
1. Port 3306 is open to everyone. What do you do first? Block it from the internet, then check the logs to see who has connected.
2. Which ports does a normal website need? 443, and 80 to send visitors on to 443."""),
        ('06', 'Linux essentials for security',
         "Move around, search, read logs, set permissions and see what is running: the commands security work uses every day.",
         """Time for this lesson: 15 minutes.

MOVE AND LOOK
    pwd                         where am I
    ls -la                      list everything, also hidden files
    cd /var/log                 go to a folder
    cat file.txt                print a file
    less file.txt               read a long file, q to leave
    head -20 file.txt           first 20 lines
    tail -f file.txt            follow new lines, Ctrl+C to stop

SEARCH
    grep "error" app.log              lines with this word
    grep -i "error" app.log           ignore capitals
    grep -rn "password" .             search a whole folder, show line numbers
    grep -c "Failed" auth.log         count the lines
    find . -name "*.env"              find by name
    find . -mtime -1                  changed in the last day
    find / -perm -4000 2>/dev/null    programs that run with their owner's rights

USERS AND PERMISSIONS
Every file has an owner, a group and "others". Each can read (r = 4), write (w = 2) and run (x = 1). Add the numbers up.
    -rw-r-----  1 asha staff  notes.txt
     owner rw-   group r--   others ---    = 640
    chmod 600 secret.txt      only the owner can read and write
    chmod 644 page.html       everyone can read, the owner can write
    chmod 755 script.sh       everyone can run it, the owner can change it
    sudo chown asha file      change the owner
Avoid 777. It lets every user on the machine change the file.

ROOT AND SUDO
root can do everything. Use your normal user, and put sudo in front of a single command when you need more. Never run a web app as root: if the app is broken into, the attacker gets root too.

PROCESSES
    ps aux                      every running process
    ps aux | grep python        only the ones with this word
    top                         live view, q to leave
    kill 1234                   ask process 1234 to stop

LOGS
    /var/log/auth.log           logins on Ubuntu and Debian
    /var/log/syslog             general system messages
    journalctl -u ssh           messages of one service
Some newer systems keep logs only in the journal. If auth.log is missing, use journalctl.
    sudo grep "Failed password" /var/log/auth.log | tail

PRACTICE
    echo "my secret" > secret.txt
    chmod 600 secret.txt
    ls -l secret.txt
The line should start with -rw------- . On WSL, do this in your Linux home folder (cd ~), because permissions often do not work on Windows drives such as /mnt/c.

CHECK YOURSELF
1. What does 640 mean? Owner reads and writes, group reads, others get nothing.
2. How do you count failed logins? sudo grep -c "Failed password" /var/log/auth.log"""),
    ]),
    ('Cryptography and login security', [
        ('07', 'Encoding, encryption and hashing',
         "Three machines that look alike and do very different jobs, and why Base64 protects nothing.",
         """Time for this lesson: 10 minutes.

THE BIG DIFFERENCE
    encoding      changes the shape      no key       anyone can undo it
    encryption    hides the content      needs a key  the right key undoes it
    hashing       makes a fingerprint    no key       cannot be undone

ENCODING
Base64 turns any data into plain letters so that it travels safely through mail or JSON. It is not protection.
    echo -n flick123 | base64          ZmxpY2sxMjM=
    echo ZmxpY2sxMjM= | base64 -d      flick123

ENCRYPTION
Symmetric: one key locks and opens. AES is the standard choice. It is fast, so it protects disks, files and network traffic. The hard part is sharing the key safely.
Asymmetric: two keys that belong together. The public key can be given to everyone. The private key stays with you. RSA and elliptic curves (ECC) work like this.
- To send a secret: lock it with the other person's public key. Only their private key opens it.
- To sign: use your own private key. Everyone can check it with your public key.
In practice both are combined. HTTPS uses asymmetric methods to agree on a key, then a fast symmetric cipher for the data.

HASHING
A hash function turns any input into a fixed-size value. SHA-256 always gives 64 hexadecimal characters.
    echo -n hello | sha256sum     2cf24dba5fb0a30e...
    echo -n Hello | sha256sum     185f8db32271fe25...
One small change gives a completely different result. Uses: check that a download is unchanged, find duplicate files, and as a part of signatures.
You cannot calculate backwards, but an attacker can guess: hash millions of common words and compare. That is why passwords need more than SHA-256 (lesson 9).

RULES FOR DEVELOPERS
- Never invent your own encryption. Use a well-known library with its safe defaults.
- Do not use MD5 or SHA-1 for security.
- Keep keys out of your code (lesson 14).

PRACTICE
1. Run: echo -n hello | sha256sum
2. Change one letter and run it again. Compare the two results.
3. Run the first command again. You get the same value every time.
In PowerShell you can use Get-FileHash on a file.

CHECK YOURSELF
1. An app stores passwords in Base64. What is wrong? Anyone who sees them can read them.
2. You must read the data again later. Encrypt or hash? Encrypt."""),
        ('08', 'HTTPS and certificates',
         "What the padlock promises, what it does not, and how a certificate proves a website's name.",
         """Time for this lesson: 10 minutes.

WHAT TLS PROTECTS
HTTPS is HTTP inside TLS. On the way between browser and server:
- nobody can read the data (confidentiality)
- nobody can change it without being noticed (integrity)
- the browser checks that the server really owns the name in the address bar (authentication)

WHAT TLS DOES NOT PROTECT
- It does not say that the site is honest. A phishing site can have a valid certificate for its own name.
- It usually does not hide which site you visit, only which pages and what you send.
- It does not protect data stored on a badly kept server.
- It does not fix bugs such as SQL injection. The attack simply travels encrypted.

HOW A CERTIFICATE WORKS
A certificate says "this public key belongs to this name". It holds the name, the public key, the dates and the signature of a certificate authority (CA).
1. The site owner proves to a CA that they control the name.
2. The CA signs the certificate with its private key.
3. Your browser already trusts a list of CAs. It checks the signature with the CA's public key.
4. It also checks the name and the dates. If anything is wrong, you see a warning.
A digital signature proves two things: who signed, and that nothing has changed since.

READ THE NAME CAREFULLY
The important part is just before the first single slash.
    https://shop.example/login               the real shop
    https://shop.example.login.test/         belongs to login.test
    https://sh0p.example/                    zero instead of the letter o

FOR YOUR OWN SITE
- Use HTTPS everywhere and send visitors from port 80 to 443.
- Let's Encrypt gives free certificates. Let the renewal run by itself and test it: sudo certbot renew --dry-run
- Add the HSTS header when HTTPS works on the whole site. It tells browsers to use only HTTPS.

WHEN YOU SEE A CERTIFICATE WARNING
Do not type a password and do not click it away. It may only be an expired certificate, but you cannot tell from the outside.

PRACTICE
Open a website you use. Click the icon next to the address and open the certificate details. Find:
- the name it was made for
- who signed it
- when it ends

CHECK YOURSELF
1. Does the padlock mean a shop is trustworthy? No. It means the connection is protected and the name matches.
2. Which key does the CA use to sign? Its private key."""),
        ('09', 'Passwords, sessions and tokens',
         "Store passwords with salt and a slow hash, add MFA or passkeys, and protect the cookie that keeps you logged in.",
         """Time for this lesson: 15 minutes.

STORING PASSWORDS
Never store the password itself, and do not encrypt it either. Store a salted, slow hash.
- Salt: a random value for each user. Two people with the same password get different hashes, and ready-made lists become useless. The salt is not secret. It is stored next to the hash.
- Slow on purpose: a normal login takes a moment, but guessing billions of passwords becomes very expensive.
Which one?
- Argon2id is the first choice today. The OWASP minimum is 19 MiB of memory, 2 rounds and 1 thread.
- bcrypt is still fine in older systems, with a work factor of 10 or more. It uses only the first 72 bytes of a password.
Do not write this yourself. Django, for example, salts and hashes passwords for you when you use its own user system.

GOOD PASSWORD RULES
- Long is better than complicated. Allow long passphrases and spaces.
- Block passwords that are known from leaks.
- Do not force people to change a good password every month.
- Limit the number of guesses.
- Tell people to use a password manager.

A SECOND PROOF
MFA combines two different kinds of proof: something you know, something you have, something you are. A code from an app is better than a code by SMS.
Passkeys go further. Your device keeps a private key and signs a challenge from the site. The key only works for the real site's name, so a phishing page gets nothing.

STAYING LOGGED IN
    session      the server keeps the data, the browser holds a random ID     easy to cancel
    JWT          the facts are inside the token, signed by the server         valid until it expires
- A JWT is signed, not hidden. Anyone who has it can read it, so never put secrets in it.
- Keep tokens short-lived, and always check the signature and the end date.
- For most websites a normal session is simpler and safer.
- Give the user a new session ID after login, and end it on the server at logout.

COOKIE FLAGS
    Set-Cookie: id=8841; HttpOnly; Secure; SameSite=Lax
- HttpOnly: scripts on the page cannot read it. A stolen session through XSS becomes much harder.
- Secure: it is only sent over HTTPS.
- SameSite=Lax or Strict: other sites cannot send it with most of their requests. This helps against CSRF.

PRACTICE
1. Log in to a site you use.
2. Press F12, then open Application (Chrome, Edge) or Storage (Firefox), then Cookies.
3. Find the login cookie. Which of the three flags does it have?
Never share or post the value of that cookie. Whoever has it may be logged in as you.

CHECK YOURSELF
1. Two users have the same hash. What was forgotten? The salt.
2. Which flag stops a script from reading a cookie? HttpOnly."""),
    ]),
    ('Web application security', [
        ('10', 'The OWASP Top 10',
         "A tour of the ten risks that hurt web apps most, and the one rule underneath most of them.",
         """Time for this lesson: 10 minutes.

WHAT IT IS
OWASP is a non-profit community for software security. Its Top 10 is a free list of the most important risks for web applications, built from real test data and a survey. The current edition is from 2025. It is a starting point, not a complete checklist.

THE LIST (2025)
1. Broken Access Control: people can see or do what they should not. Lesson 13.
2. Security Misconfiguration: debug mode, default passwords, open storage. Lesson 14.
3. Software Supply Chain Failures: a bad or outdated package, or a hacked build system. Lesson 14.
4. Cryptographic Failures: missing or weak encryption, badly stored passwords. Lessons 7 to 9.
5. Injection: input becomes part of a command. It includes SQL injection and XSS. Lessons 11 and 12.
6. Insecure Design: the plan itself is unsafe. Lesson 18.
7. Authentication Failures: weak login, no limit on guesses, bad sessions. Lesson 9.
8. Software or Data Integrity Failures: updates or data are trusted without a check.
9. Security Logging and Alerting Failures: nobody notices the attack. Lesson 19.
10. Mishandling of Exceptional Conditions: errors that reveal too much, or leave a door open. New in 2025.

HOW DEVELOPERS USE IT
- While planning: which of the ten could happen in this feature?
- While reviewing code: a shared list of questions.
- While learning: a map of what to study next.

THE GOLDEN RULE
Never trust user input. Input is everything that comes from outside:
- form fields, also hidden ones
- the address and everything after the question mark
- headers and cookies
- uploaded files and their names
- answers from other systems
JavaScript checks in the browser are friendly for users, but they are not security. Check again on the server.

HOW TO CHECK INPUT
- Say what is allowed, not what is forbidden. An age is a whole number from 0 to 130.
- Check type, length, range and format.
- Look up important values yourself. The price comes from your database, never from the form.
- Checking input does not replace the special protection for SQL (lesson 11) and HTML (lesson 12).

PRACTICE
Take an app that you have built. Make a table with the ten categories on the left, and on the right one feature of your app that it could touch. Mark the two that worry you most. You will need this list in the final challenge.

CHECK YOURSELF
1. A page sends the price with the order. Is that safe? No. The visitor can change it.
2. Is an app safe when it passes all ten? Safer, but the list does not cover everything."""),
        ('11', 'SQL injection',
         "How input becomes part of a database command, what an attacker gains, and the fix that really works.",
         """Time for this lesson: 20 minutes, most of it in the lab.

HOW IT HAPPENS
The app builds a sentence for the database by gluing text together:
    # dangerous
    q = "SELECT * FROM users WHERE name = '" + name + "'"
With the name asha, the database sees:
    SELECT * FROM users WHERE name = 'asha'
But if the visitor types ' OR 1=1 -- the database sees:
    SELECT * FROM users WHERE name = '' OR 1=1 --'
The quote closes the text. OR 1=1 is always true, so every row matches. The two dashes turn the rest into a comment. The input has become part of the command.

WHAT AN ATTACKER GAINS
- Log in without a password.
- Read other tables: users, addresses, orders.
- Change or delete data.
- Even when the page shows no result, the attacker can ask yes or no questions and watch how the page behaves. This is called blind SQL injection.

THE FIX: PARAMETERISED QUERIES
Send the command and the data separately. The database never mixes them.
    # Python
    cursor.execute("SELECT * FROM users WHERE name = %s", [name])
    // Node with mysql2
    db.execute("SELECT * FROM users WHERE name = ?", [name])
    # Django
    User.objects.filter(username=name)
An ORM such as Django's does this for you. Be careful with raw(), extra() and every place where you build SQL text yourself.
Names of tables and columns cannot be sent as parameters. If the user may choose a sort order, compare it with a fixed list of allowed names.

THE SECOND WALL
- Give the app's database user only the rights it needs.
- Do not show database errors to visitors. Log them instead.
- Watch the logs for strange quotes and many errors.

WHAT DOES NOT WORK
Removing quotes or blocking words such as SELECT. There are too many ways around it, and people with names like O'Brien cannot sign up.

PRACTICE (LEGAL LAB)
1. Log in at portswigger.net/web-security and open the topic SQL injection.
2. Solve one Apprentice lab, for example the one with a WHERE clause that shows hidden products, or the one with a login bypass.
3. Stuck for five minutes? Read the solution, then do it again without help.
4. Search your own code for queries that are built with + or with f-strings.
Use these tricks only in the lab or on your own app.

CHECK YOURSELF
1. Why is a parameter safe even when it contains a quote? Because it is sent as data and is never read as a command.
2. Your friend removes all quotes by hand. Enough? No. Use parameters."""),
        ('12', 'XSS and CSRF',
         "When a comment turns into code, when another site uses your login, and how to stop both.",
         """Time for this lesson: 15 minutes.

XSS IN ONE SENTENCE
Cross-site scripting (XSS) means that an attacker's JavaScript runs inside your page, in your visitor's browser. It can then do what the visitor can do: read the page, send requests, show a fake login.

THREE KINDS
- Stored: the script is saved, for example in a comment, and runs for everyone who opens the page.
- Reflected: the script is in a link. The server puts it straight back into the page, for example in "You searched for ...".
- DOM-based: your own JavaScript takes a value, for example from the address, and writes it into the page.

THE FIX: OUTPUT ENCODING
Turn special characters into harmless text at the moment you put them into the page.
    <script>    becomes    &lt;script&gt;
- Django templates, React and most modern frameworks do this by default.
- Dangerous exceptions: |safe and mark_safe in Django, dangerouslySetInnerHTML in React, innerHTML in JavaScript.
- Use textContent instead of innerHTML when you only need text.
- If users may write HTML, clean it with a well-known sanitiser library.

THE SECOND WALL: CSP
A Content Security Policy is a header that says where scripts may come from.
    Content-Security-Policy: default-src 'self'; script-src 'self'
Even if somebody gets a script into the page, the browser refuses to run it. HttpOnly cookies help as well.

CSRF IN ONE SENTENCE
Cross-site request forgery (CSRF) means that another website makes your browser send a request to a site where you are logged in. The browser may add your cookie by itself, so the site thinks that it was you.

THE FIX
- A CSRF token: a secret random value in every form. The other site cannot read it. In Django: {% csrf_token %}
- SameSite cookies as a second wall.
- Never change data with a GET request. A simple link or picture could trigger it.
- Ask for the password again before very important actions.

THE DIFFERENCE
    XSS     attacker's code runs in your site        abuses the user's trust in the site
    CSRF    another site sends a request             abuses the site's trust in the user
An XSS hole can also break CSRF protection, because the script can read the token. Fix XSS first.

PRACTICE (LEGAL LAB)
At portswigger.net/web-security, open Cross-site scripting and solve one Apprentice lab about reflected XSS. Then search your own project for innerHTML, |safe and dangerouslySetInnerHTML, and ask of each one: can a user influence this value?

CHECK YOURSELF
1. A comment box prints exactly what people type. Which problem? Stored XSS.
2. Why does a CSRF token help? The other site does not know the secret value."""),
        ('13', 'Broken access control',
         "Change one number in the address and see a stranger's order: number one on the OWASP list, and how to fix it.",
         """Time for this lesson: 15 minutes.

TWO DIFFERENT QUESTIONS
- Authentication: who are you? Login, password, passkey.
- Authorisation: what may you do? This is checked for every action.
Many apps check the first and forget the second.

IDOR
Insecure direct object reference: the address contains a number that points straight at the data, and nobody checks whether it is yours.
    /orders/5     your order
    /orders/6     somebody else's order, and it opens
No special tool is needed. That is why it is so common, and so serious.

OTHER FORMS
- A normal user opens /admin directly. The button was hidden, but the page was not protected.
- A user adds role=admin to a request, and the server saves it.
- The page is protected, but the API behind it is not.
- Reading is protected, but changing or deleting is not.

THE FIX: CHECK ON THE SERVER, EVERY TIME
    # dangerous
    order = Order.objects.get(id=order_id)

    # safe: only look inside this user's orders
    order = get_object_or_404(Order, id=order_id, user=request.user)
- Refuse by default, then allow what each role needs.
- Put the check in one shared place, so that nobody forgets it.
- Never trust a user ID or a role that comes from the browser. Take it from the session.
- Choose the list of fields that a form may change.
- Long random IDs make guessing harder, but they do not replace the check.
- Write a test for it: user A asks for user B's data and must get 403 or 404.

HOW TO TEST YOUR OWN APP
1. Make two normal accounts and one admin.
2. As user A, collect the addresses of your own things.
3. Log in as user B and open them.
4. Try the admin pages as a normal user, and as somebody who is not logged in.
5. Repeat with POST, PUT and DELETE, not only with GET.

PRACTICE (LEGAL LAB)
At portswigger.net/web-security, open Access control and solve one Apprentice lab, for example the one where a request parameter controls the user ID. Remember which one you did. You will solve it again with Burp Repeater in lesson 17.

CHECK YOURSELF
1. The delete button is hidden for normal users. Is that safe? No. The request can be sent without the button.
2. Why can 404 be better than 403? It does not even reveal that the thing exists."""),
        ('14', 'Misconfiguration and dependencies',
         "Leaked keys, debug mode, default passwords and old packages: the holes that need no hacking at all.",
         """Time for this lesson: 5 minutes.

LEAKED SECRETS
Keys, passwords and tokens do not belong in your code.
- Read them from environment variables or a secret manager.
- Put .env in .gitignore before the first commit, and share a .env.example with empty values.
- Everything that you send to the browser is public, also in minified JavaScript.
If a key has leaked:
1. Cancel it at the provider at once. Deleting the line does not help, because git keeps the history and robots copy new commits quickly.
2. Make a new key with as few rights as possible.
3. Check the logs: was the old key used?

DEBUG MODE
Detailed error pages show code, paths and settings. They are for your own computer.
    DEBUG = False                         # Django, on the live site
    ALLOWED_HOSTS = ["shop.example"]
    python manage.py check --deploy       # lists unsafe settings
Show visitors a friendly error page, and write the details to a log.

DEFAULT PASSWORDS AND OPEN DOORS
- Change every default login: routers, cameras, databases, admin panels.
- Close test pages, sample apps and folder listings.
- Check that storage buckets are private.
- Turn off what you do not use.

OUTDATED PACKAGES
Most of an app is code that other people wrote. A known hole in one package is a hole in your app.
    npm audit                 # JavaScript
    npm audit fix             # installs compatible updates
    pip install pip-audit     # Python, once
    pip-audit
- Read what an update changes, then run your tests.
- Be careful with npm audit fix --force. It can install big changes that break your app.
- Not every warning can really be reached in your app, but look at high and critical ones first.
- Keep the lock file in git, and remove packages that you no longer use.
- Check the spelling before you install. Attackers publish packages with almost the same name.
- Dependabot on GitHub can open update requests for you.

PRACTICE
Run npm audit in one of your JavaScript projects, or pip-audit in a Python project. Pick the first warning and write down the package, how serious it is and which version fixes it.

CHECK YOURSELF
1. You pushed a key and deleted it one minute later. Safe? No. Cancel it.
2. Why is debug mode dangerous on a live site? It tells strangers how your app is built."""),
    ]),
    ('Ethical hacking', [
        ('15', 'The penetration testing process',
         "Five calm steps from a signed scope to a useful report, plus CVE numbers and CVSS scores.",
         """Time for this lesson: 10 minutes.

WHAT IT IS
A penetration test is an attack with permission. The goal is not to break in as deeply as possible. The goal is to help the owner fix what matters.

THE FIVE STEPS
1. Scope: agree in writing what may be tested, when, how and who to call. No paper, no test.
2. Reconnaissance: collect information. Passive means looking at public sources. Active means touching the target, so it needs permission.
3. Scanning: find hosts, open ports, services and versions.
4. Exploitation: prove carefully that a weakness is real, with as little effect as possible. One example record is enough. Never copy a whole database.
5. Reporting: explain what you found, how bad it is and how to fix it. Then test again after the fix.

WHAT A GOOD FINDING CONTAINS
- A clear title
- The problem, in one or two sentences
- The impact: what could really happen
- Steps to reproduce
- The fix
- How serious it is, and why

CVE: THE NAME TAG
A CVE ID is a public number for one known weakness, such as CVE-2021-44228. It has the year and a number. Everybody uses the same name, so tools and people can talk about the same thing. You can search for them at nvd.nist.gov or cve.org.

CVSS: THE SCORE
    0.1 to 3.9     low
    4.0 to 6.9     medium
    7.0 to 8.9     high
    9.0 to 10.0    critical
The score describes how severe the weakness is in general. The risk for you also depends on your own situation:
- Can the machine be reached from the internet?
- Is the weakness already being used in real attacks?
- What data is behind it?
- Is there another layer of protection?
A 7.5 on your public login page can be more urgent than a 9.8 on a machine that is switched off.

PRACTICE
Look up CVE-2021-44228, or another one that interests you. Then explain it in two sentences for a friend who does not work with computers. First: what is wrong? Second: what could an attacker do with it?

CHECK YOURSELF
1. You find an open door on a server that is not in the scope. What now? Stop and tell your contact.
2. Which step do clients pay for? The report, because it lets them fix things."""),
        ('16', 'Scanning with Nmap',
         "Find hosts, open ports and versions on your own machine, and read the result like a defender.",
         """Time for this lesson: 10 minutes.

BEFORE YOU START
Scan only your own machines or a lab that allows it. The Nmap project offers scanme.nmap.org for a few light test scans. Read its rules first. Do not scan networks at school or work without permission.

INSTALL
    sudo apt install nmap        # Ubuntu, Debian, WSL
    nmap --version
For Windows and macOS there is an installer at nmap.org.

THE THREE QUESTIONS
    nmap -sn 192.168.1.0/24      # who is there? (your own home network)
    nmap localhost               # which ports are open?
    nmap -sV localhost           # which service and version?

MORE USEFUL OPTIONS
    nmap -p 22,80,443 localhost  # only these ports
    nmap -p- localhost           # all 65535 ports, slower
    nmap -sU -p 53 localhost     # UDP, needs sudo
    nmap -oN result.txt localhost  # save the result
Without -p, Nmap checks the 1,000 most common TCP ports. A service on an unusual port is easy to miss.

READING THE RESULT
    PORT     STATE     SERVICE   VERSION
    22/tcp   open      ssh       OpenSSH ...
    80/tcp   closed    http
    3306/tcp filtered  mysql
- open: a program accepts connections.
- closed: the machine answers, but no program listens there.
- filtered: no clear answer. A firewall is probably in the way.
The name under SERVICE is a guess from the port number, unless you use -sV.

FROM SCAN TO ACTION
For each open port, ask:
1. Do I know this program?
2. Do I need it?
3. Who must be able to reach it?
4. Is the version up to date? Search for the version together with "CVE".
Remember that a version alone is not proof. Linux systems often repair a hole without changing the main version number.

ON WSL
nmap localhost inside WSL looks at the Linux side. Programs that run on Windows may not appear. That is normal.

PRACTICE
Run nmap -sV localhost. Explain every line in your own words: port, state, program and whether you need it. No open ports? Start a small web server in a second terminal with python3 -m http.server 8000 and scan again. Stop it with Ctrl+C afterwards.

CHECK YOURSELF
1. What does filtered mean? Probably a firewall blocks the check.
2. Why should defenders scan? To find open doors before somebody else does."""),
        ('17', 'Testing with Burp Suite',
         "Catch a request in the air, change it and send it again with Proxy and Repeater.",
         """Time for this lesson: 15 minutes.

WHAT IT DOES
Burp Suite sits between your browser and the website. You can read, stop, change and repeat every request. The Community Edition is free and is enough for this course.
Use it only on your own apps and in practice labs.

FIRST START
1. Open Burp and choose a temporary project with the default settings.
2. Go to Proxy, then Intercept, then Open browser. Burp's own browser is already set up.
3. Open the lab in that browser.

PROXY
- Intercept on: every request waits for you. Forward sends it on. Drop throws it away.
- Intercept off: requests pass normally, but they are still written to HTTP history.
Page does not load? Intercept is probably still on.
Tip: work with intercept off, click through the site, then read the HTTP history.

REPEATER
1. Find an interesting request in the HTTP history.
2. Right-click it and choose Send to Repeater (Ctrl+R).
3. Change one thing in the request.
4. Press Send and read the answer on the right.
5. Repeat.

WHAT TO TRY IN A LAB
- Change an ID to another user's ID.
- Remove the cookie. Does the page still answer?
- Change GET to POST, or remove a parameter.
- Send a value that is too long, negative or empty.

READING THE ANSWER
- 200 with somebody else's data: broken access control.
- 401 or 403: the check works.
- 302 to the login page: usually fine, but read the body too. Sometimes the data is still in it.
- 500: your input confused the server. In a lab, that is worth a closer look.
Look at the length of the answer as well. The same status with another length means that something changed.

GOOD HABITS
- Change only one thing at a time.
- Name your Repeater tabs.
- Save the request and the answer for each finding. You need them for the report.

PRACTICE (LEGAL LAB)
Open the access control lab from lesson 13 again. This time:
1. Log in with the account that the lab gives you.
2. Find the request for your account page in the HTTP history.
3. Send it to Repeater and change the user in it.
4. Read the answer and solve the lab.

CHECK YOURSELF
1. You want to send the same request twenty times with small changes. Which tool? Repeater.
2. Why does hiding a button not help against Burp? Burp sends the request without using the page."""),
    ]),
    ('Defence and final challenge', [
        ('18', 'Threat modelling with STRIDE',
         "Draw your app, mark the borders and find problems before you write the code.",
         """Time for this lesson: 10 minutes.

WHY
A design problem is cheap to fix on paper and expensive to fix in a finished app. Threat modelling is a planned conversation about what could go wrong.

FOUR QUESTIONS
1. What are we building?
2. What can go wrong?
3. What are we going to do about it?
4. Did we do a good job?

DRAW THE DATA FLOW
Use boxes for people and programs, a cylinder for storage and arrows for data.
    [Browser] --login--> | [Web app] --query--> (Database)
                         |      |
                         |      +--mail--> [Mail service]
                    border: internet / our servers
A trust border is a line where data moves from a place you do not control to a place you do. Most problems sit on these lines.

STRIDE
    letter  threat                    question                                typical defence
    S       Spoofing                  can someone pretend to be another?      MFA, strong login
    T       Tampering                 can someone change the data?            signatures, server checks
    R       Repudiation               can someone deny what they did?         good logs
    I       Information disclosure    can secrets get out?                    encryption, permissions
    D       Denial of service         can someone stop the service?           limits, scaling
    E       Elevation of privilege    can a user become an admin?             checks on every action

EXAMPLE: A LOGIN PAGE
- S: somebody tries leaked passwords. Add MFA and limit the guesses.
- T: somebody changes the "return to" address and sends users to a fake site. Allow only your own addresses.
- R: a user denies a login. Log the time, the account and the source.
- I: "this email does not exist" tells strangers who has an account. Answer "email or password is wrong" for both cases.
- D: thousands of login attempts keep the slow password hash busy. Limit per address and per account.
- E: the form accepts an extra field, role=admin. Accept only the fields you expect.

WHAT TO DO WITH EACH THREAT
- Fix it: add a defence.
- Avoid it: leave the feature out.
- Pass it on: let a specialised service do it, for example for payments.
- Accept it: write down who decided this, and why.
Start with the threats that are both likely and harmful. Look at the model again when the app changes.

PRACTICE
Draw the login page of your own app with its data flow. Find one threat for one STRIDE letter and write down a defence.

CHECK YOURSELF
1. "I never ordered that", and you have no logs. Which letter? R.
2. Where do you look first in the drawing? Where an arrow crosses a trust border."""),
        ('19', 'Logging and detection',
         "What to write down, what must never be in a log, and how an attack looks line by line.",
         """Time for this lesson: 10 minutes.

A GOOD LOG LINE
It answers: when, who, from where, what, and did it work?
    2026-03-14T03:01:02Z login user=asha ip=203.0.113.9 result=fail
Use one format everywhere, and one time zone (UTC is easiest).

WHAT TO LOG
- Logins that worked and logins that failed
- Refused access (403)
- Changes to passwords, MFA, roles and permissions
- Actions by admins
- Payments and exports of data
- Errors on the server

WHAT NEVER TO LOG
- Passwords, also wrong ones. They are often almost right.
- Session IDs, tokens and API keys
- Full card numbers and other very personal data
Many people and tools can read a log. Hide such values before they are written. Also clean line breaks out of user input, so that nobody can write fake lines into your log.

KEEP LOGS SAFE
- Send them to another machine. An attacker likes to delete the traces.
- Limit who can read and change them.
- Decide how long to keep them. In India, CERT-In asks many organisations to keep logs for 180 days.

HOW ATTACKS LOOK
Brute force: many failures for one account, then perhaps a success.
    03:01:02 user=asha ip=203.0.113.9 fail
    03:01:03 user=asha ip=203.0.113.9 fail
    03:01:04 user=asha ip=203.0.113.9 fail
    ... 50 lines ...
    03:01:59 user=asha ip=203.0.113.9 ok       <- act now
Password spraying: one or two guesses for each of many accounts. No single account looks strange, so you must also count per address.
Credential stuffing: many accounts and many addresses, with passwords from old leaks.

SIEM AND SOC
- SIEM: a system that collects logs from everywhere, connects them and raises alarms by rules. Example: ten failed logins in one minute.
- SOC: the team that watches the alarms and reacts.
Too many false alarms make people stop looking. Improve the rules all the time, and give every alarm a clear next step.

START SMALL
Without a SIEM, one simple alert already helps: "more than 20 failed logins in 5 minutes". On Ubuntu:
    sudo grep "Failed password" /var/log/auth.log | tail -20

PRACTICE
Write five to eight log lines that show a brute-force login attack. Include the time, user, address and result. Then write one sentence: which rule would have found it?

CHECK YOURSELF
1. 500 users each have one failed login from the same address. What is it? Password spraying.
2. Why not log wrong passwords? Because they are often one typing mistake away from the real one."""),
        ('20', 'Incident response',
         "Six steps for the day something goes wrong, and what to do in the first minutes after a key leaks.",
         """Time for this lesson: 5 minutes.

THE SIX STEPS
1. Prepare: backups that you have tested, a contact list, clear roles and a short written plan.
2. Detect: is it real? What is affected? Since when? Start a timeline and write down every step.
3. Contain: stop it from spreading. Take the machine off the network, lock accounts, cancel keys.
4. Remove: find the way in and close it. Remove malware and accounts that the attacker made.
5. Recover: restore from a clean backup, bring the system back and watch it closely.
6. Learn: what happened, what worked, what do we change? Look at the process and do not blame people.

KEEP THE EVIDENCE
Do not wipe the machine at once. Copy logs and take a snapshot first. Disconnecting it from the network is often better than switching it off, because evidence in memory is lost when it stops.

WHEN AN API KEY LEAKS
First three actions:
1. Cancel the key now. Do not wait for the investigation.
2. Check the logs and the bill: who used it, when and for what?
3. Make a new key with fewer rights, store it safely and tell your team.
Then find out how it leaked, so that it does not happen again.

WHEN YOU SEE A RANSOM NOTE
1. Take the machine off the network: cable out, Wi-Fi off.
2. Tell your security team or get professional help.
3. Do not connect your backup drive to that machine.
Paying does not guarantee that you get your data back.

WHO TO TELL
- Your team and the person who decides
- Customers, if their data is affected
- The authorities, where the law asks for it. In India, many organisations must report certain cyber incidents to CERT-In within six hours of noticing them. Data protection rules can add more duties. Check what applies to you before anything happens.
- In India, people can report cybercrime at cybercrime.gov.in or by calling 1930.

A ONE-PAGE PLAN
    Who decides?          name, phone
    Who is technical?     name, phone
    Hosting support       link, account number
    Where are backups?    place, last test
    How to cancel keys    links to each provider
    Who must be told?     list, time limit
Keep a copy that you can reach when your systems are down.

PRACTICE
Write down your own first three actions after an API key leak, with the real link to the page where you would cancel it. Put the note where your team can find it.

CHECK YOURSELF
1. A laptop shows a ransom note. What comes first? Take it off the network.
2. Why no blame in the last step? People who fear blame hide problems, and then nobody learns."""),
        ('21', 'Final challenge: review your own app',
         "Check one of your own projects in four steps and write up one finding like a professional.",
         """Time for this lesson: 10 minutes for a first round. Take longer if you like.

THE CHALLENGE
Choose one of your own projects and look at it with the eyes of an attacker. Work on a copy on your own computer, not on a live site with real users.

CHECK 1: INJECTION
    grep -rnE "SELECT|INSERT|UPDATE|DELETE" --include=*.py --include=*.js .
    grep -rnE "innerHTML|dangerouslySetInnerHTML|mark_safe" .
- Is any query built by gluing text together?
- Is user input printed without encoding?

CHECK 2: ACCESS CONTROL
- Make two accounts. Can B open, change or delete something that belongs to A?
- Can a normal user open an admin page or call the API behind it?
- What can you reach without logging in?

CHECK 3: SECRETS
    grep -rniE "api_key|secret|password" --exclude-dir=node_modules --exclude-dir=.git .
    git log -p --all -S "api_key"
- Are there keys in the code or in the git history? Then cancel them and make new ones.
- Is .env in .gitignore? Is debug mode off on the live site?

CHECK 4: PACKAGES
    npm audit
    pip-audit
- Which warning is the most serious, and which version fixes it?

WRITE UP ONE FINDING
Use this example as a model.
    Title       Any logged-in user can read every order
    Problem     The page /orders/<id> does not check who owns the order.
    Impact      Names and addresses of all customers can be read.
    Reproduce   1. Log in as user A.
                2. Open /orders/6, which belongs to user B.
                3. The order of user B is shown.
    Fix         Look up the order together with the current user, and
                return 404 if it does not match. Add a test for it.
    Severity    High: easy to do, and personal data is affected.
Found nothing? Then describe what you checked and how. That is a useful result too.

WHAT YOU HAVE LEARNED
You can explain risk, follow a request, read logs, choose the right kind of cryptography, recognise the most common web holes, scan your own machine, repeat a request in Burp and plan for a bad day. That is a solid foundation.
To be honest: it does not make you an advanced professional yet. That takes months of regular practice.

WHERE TO GO NEXT
1. Continue with the PortSwigger Web Security Academy labs. Finish all Apprentice labs on one topic before you start the next.
2. Then try the beginner paths on TryHackMe.
3. Fix one real problem in one of your own projects every week.
4. Keep a notebook: what you tried, what happened and why.
Always stay legal: your own systems, official labs, or written permission.

CHECK YOURSELF
1. Your friend's website has a hole, and nobody asked you to test it. What do you do? Do not touch it. Tell your friend and offer to help.
2. What are the four parts of a finding? Problem, impact, steps to reproduce and fix."""),
    ]),
]

# Length of each finished video
DURATIONS = {
    '01': '01:44', '02': '01:47', '03': '01:50', '04': '01:50',
    '05': '01:58', '06': '01:44', '07': '01:41', '08': '02:00',
    '09': '02:00', '10': '01:43', '11': '01:55', '12': '01:50',
    '13': '01:50', '14': '01:40', '15': '01:38', '16': '01:39',
    '17': '01:42', '18': '01:38', '19': '01:41', '20': '01:37',
    '21': '01:41',
}


def add_course(apps, schema_editor):
    Category = apps.get_model('courses', 'Category')
    Course = apps.get_model('courses', 'Course')
    Module = apps.get_model('courses', 'Module')
    Lesson = apps.get_model('courses', 'Lesson')
    if Course.objects.filter(slug=SLUG).exists():
        return
    category = Category.objects.filter(name__iexact='Cybersecurity').first()
    if category is None:
        category, _ = Category.objects.get_or_create(slug='cybersecurity', defaults={'name': 'Cybersecurity'})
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
        ('courses', '0014_bigger_course_prices'),
    ]

    operations = [
        # Going back leaves the course alone, because students may have progress in it.
        migrations.RunPython(add_course, migrations.RunPython.noop),
    ]
