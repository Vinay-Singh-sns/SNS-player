# SNS Player ke online updates

Yeh setup sirf repository owner ke liye hai. App use ya share karne ke liye sirf installer chahiye.

## Ek baar GitHub par setup karein

Update button ka source [Vinay-Singh-sns/SNS-player](https://github.com/Vinay-Singh-sns/SNS-player) hai. App public stable GitHub Releases ko padhta hai. Is ZIP ko extract karne ya installer install karne se GitHub par kuch publish nahi hota.

1. ZIP extract karke us folder mein **Open in Terminal** karein jahan `enable-updates.sh` hai.
2. Git aur GitHub CLI install karein. Browser mein GitHub login complete karein. Agar pehle se authenticated hain aur workflow write access hai to login skip kar sakte hain.

```bash
sudo apt update
sudo apt install git gh
gh auth login --hostname github.com --web --git-protocol https --scopes workflow
```

3. Neeche ka command **bina sudo** chalayein.

```bash
bash enable-updates.sh
```

4. Script repository ka checkout `github-source` mein banayegi aur source files ki list dikhayegi. Sirf tab `PUBLISH` type karein jab listed source, GPL license aur workflow ko public repository mein push karna hai. Khaali Enter se cancel hoga. Script aapke videos, settings, local installers ya login token ko commit nahi karti. Agar repository mein kisi app file ka alag version pehle se hai, script push se pehle rukegi. Aise mein changes ko manually merge karein.
5. [Actions](https://github.com/Vinay-Singh-sns/SNS-player/actions) mein **SNS Player release** ka result dekhein. Tests pass hone par [Releases](https://github.com/Vinay-Singh-sns/SNS-player/releases) par naya installer aur SHA256SUMS dikhne chahiye. Workflow ko repository mein run karne ki permission aur releases ke liye contents write access chahiye. Pehli normal run v1.1.1 banayegi. Version ka aakhri number workflow ke run number se aata hai.
6. Ab installed SNS Player mein **Update** dabayein. Naya version mila to **Install and restart** aur Ubuntu ki authorization ke baad app restart hoga.

## Aage ke changes

Future edits `github-source/app/` mein karein. Har baar poora setup repeat nahi karna hai. Changes dekhkar sirf intended files commit karein. Agar repository protected hai to pull request se merge karein.

```bash
cd github-source
git status
git diff
git add app/main.py
git commit -m "Update playback controls"
git push
```

Yeh example main.py ke liye hai. Apne actual edits ke files choose karein. Default branch par app, data, build.sh ya release workflow ke change se Ubuntu 24.04 build aur tests chalenge. Workflow ko manually bhi **Actions → SNS Player release → Run workflow** se chala sakte hain. Naye build ke baad log apne app ke Update button se upgrade kar sakte hain. Unke computers par background mein update install nahi hota.

## Manual setup ya existing checkout

Agar aapke paas pehle se working copy hai, ZIP se app, data, tests, build.sh, README.md, LICENSE aur **.github/workflows/release.yml** ko repository root mein merge karein. Files app mein Ctrl+H se hidden .github folder dikhega. ZIP ko sirf ek archive ki tarah upload karne se workflow nahi chalega. Review karke changes default branch mein push/merge karein. Agar login mein workflow permission missing ho, GitHub CLI ke `gh auth refresh -h github.com -s workflow` se permission lein aur pending push retry karein.

## Release ko manually banana

Local build ke liye example command use karein. Version number ko latest published version se bada rakhein.

```bash
SNS_VERSION=1.1.2 sh build.sh
```

GitHub par stable release ka tag `v1.1.2` aur attached files `dist/sns-player_1.1.2_all.deb` aur `dist/SHA256SUMS` honi chahiye. Draft ya prerelease select na karein. Installer ka version tag se match karna zaroori hai. Agar pehle manual release bana chuke hain to automated workflow mein version series ko usse aage rakhein.

## Agar update na mile

- **No public release** ka matlab release abhi publish nahi hui, repository private hai ya URL badla hai. Script repository ko public nahi banati.
- **Checksum mismatch** aaye to download ko install na karein. Published assets aur build ko check karein.
- GitHub access na ho to **Update → Open .deb** se apne trusted source ka naya version choose karein. Local mode publisher authenticate nahi karta.
- App install karne ke liye Ubuntu admin authorization maangta hai. Password app ko nahi diya jaata. Online update ke liye GitHub account sirf publisher ko chahiye.
