#pragma once
#include <QtNetwork>
#include <QtWidgets>

// Download into a private directory. Only the package manager runs with
// elevation and receives the validated local filename, never a remote URL.
class Updater : public QObject {
    const QString repo = "Vinay-Singh-sns/SNS-player";
    const QString api = "https://api.github.com/repos/" + repo + "/releases/latest";
    static constexpr int limit = 32 * 1024 * 1024;
    QNetworkAccessManager net;
    QTemporaryDir folder;
    QString file, version;
    QByteArray digest;
    bool active = false;

  public:
    std::function<void(QString)> fail;
    std::function<void()> done;
    std::function<void(QString)> message;
    explicit Updater(QObject *p) : QObject(p) {}
    static bool validVersion(const QString &s) {
        static QRegularExpression re(R"(\A(0|[1-9][0-9]{0,8})(\.(0|[1-9][0-9]{0,8})){2}\z)");
        return re.match(s).hasMatch();
    }
    static bool safe(const QUrl &url) {
        static const QStringList hosts = {
            "github.com", "api.github.com", "objects.githubusercontent.com",
            "release-assets.githubusercontent.com", "github-releases.githubusercontent.com"};
        return url.isValid() && url.scheme() == "https" && url.userInfo().isEmpty() &&
               url.port(443) == 443 && hosts.contains(url.host());
    }
    void fetch(QUrl url, int max, std::function<void(QByteArray)> then, int redirects = 5) {
        if (!safe(url) || redirects < 0)
            return fail("Unexpected download location.");
        QNetworkRequest req(url);
        req.setAttribute(QNetworkRequest::RedirectPolicyAttribute,
                         QNetworkRequest::ManualRedirectPolicy);
        req.setTransferTimeout(20000);
        req.setRawHeader("User-Agent", "SNS-Player/" SNS_VERSION);
        auto reply = net.get(req);
        connect(reply, &QNetworkReply::readyRead, this, [=] {
            if (reply->bytesAvailable() > max)
                reply->abort();
        });
        connect(reply, &QNetworkReply::finished, this, [=] {
            reply->deleteLater();
            if (reply->error() != QNetworkReply::NoError)
                return fail(reply->errorString());
            auto redirect = reply->attribute(QNetworkRequest::RedirectionTargetAttribute).toUrl();
            if (!redirect.isEmpty())
                return fetch(url.resolved(redirect), max, then, redirects - 1);
            if (reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt() != 200 ||
                reply->bytesAvailable() <= 0 || reply->bytesAvailable() > max)
                return fail("Unexpected release response.");
            then(reply->readAll());
        });
    }
    void start() {
        fetch(api, 2 * 1024 * 1024, [this](QByteArray bytes) {
            auto release = QJsonDocument::fromJson(bytes).object();
            auto tag = release["tag_name"].toString();
            version = tag.mid(1);
            if (!tag.startsWith("v") || !validVersion(version) || release["draft"].toBool() ||
                release["prerelease"].toBool())
                return fail("Invalid public release.");
            if (QVersionNumber::fromString(version) <= QVersionNumber::fromString(SNS_VERSION))
                return fail("You have the latest version.");
            auto name = "sns-player_" + version + "_" + SNS_ARCH + ".deb";
            auto base = "https://github.com/" + repo + "/releases/download/" + tag + "/";
            QStringList files;
            for (auto entry : release["assets"].toArray()) {
                auto asset = entry.toObject();
                auto item = asset["name"].toString();
                if (asset["browser_download_url"].toString().compare(base + item, Qt::CaseInsensitive) ==
                    0)
                    files << item;
            }
            if (!files.contains(name) || !files.contains("SHA256SUMS"))
                return fail("No compatible installer is available.");
            message("Downloading SNS Player " + version + "…");
            fetch(base + "SHA256SUMS", 65536, [=](QByteArray sums) {
                for (auto line : sums.split('\n')) {
                    auto parts = line.simplified().split(' ');
                    if (parts.size() == 2 && parts[1] == name.toUtf8() && parts[0].size() == 64) {
                        auto expected = parts[0];
                        return fetch(base + name, limit,
                                     [=](QByteArray data) { stage(data, expected); });
                    }
                }
                fail("Missing installer checksum.");
            });
        });
    }
    bool local(QString source) {
        QFile f(source);
        if (!f.open(QFile::ReadOnly) || f.size() > limit || f.size() < 1)
            return false;
        version.clear();
        stage(f.read(limit + 1), {});
        return active;
    }
    static QString metadata(QString path) {
        QProcess cmd;
        cmd.start("/usr/bin/dpkg-deb", {"--field", path, "Package", "Version", "Architecture"});
        if (!cmd.waitForFinished(4000) || cmd.exitCode() != 0)
            return {};
        auto lines = cmd.readAllStandardOutput().split('\n');
        if (!lines.contains("Package: sns-player") || !lines.contains("Architecture: " SNS_ARCH))
            return {};
        for (auto line : lines)
            if (line.startsWith("Version: "))
                return QString::fromLatin1(line.mid(9));
        return {};
    }
    void stage(QByteArray bytes, QByteArray expected) {
        digest = QCryptographicHash::hash(bytes, QCryptographicHash::Sha256).toHex();
        if (!folder.isValid() || bytes.size() > limit || bytes.isEmpty() ||
            (!expected.isEmpty() && expected != digest))
            return fail("Installer verification failed.");
        file = folder.filePath("sns-player.deb");
        QFile f(file);
        if (!f.open(QFile::WriteOnly) || f.write(bytes) != bytes.size() || !f.flush())
            return fail("Could not save installer.");
        f.close();
        auto v = metadata(file);
        if (!validVersion(v) || (!version.isEmpty() && v != version) ||
            QVersionNumber::fromString(v) <= QVersionNumber::fromString(SNS_VERSION))
            return fail("Expected a newer SNS Player package for " SNS_ARCH ".");
        if (qEnvironmentVariableIsSet("SNS_TEST_NO_INSTALL"))
            return fail("Verified offline.");
        active = true;
        message("Approve installation in Ubuntu…");
        auto proc = new QProcess(this);
        connect(proc, &QProcess::errorOccurred, this, [this](auto error) {
            if (error == QProcess::FailedToStart) {
                active = false;
                fail("Could not start Ubuntu authorization.");
            }
        });
        connect(proc, qOverload<int, QProcess::ExitStatus>(&QProcess::finished), this,
                [this, v](int exit, QProcess::ExitStatus status) {
                    active = false;
                    if (exit != 0 || status != QProcess::NormalExit)
                        return fail("Installation cancelled or unsuccessful.");
                    QProcess check;
                    check.start("/usr/bin/dpkg-query", {"-W", "-f=${Status} ${Version}", "sns-player"});
                    if (!check.waitForFinished(4000) ||
                        check.readAllStandardOutput().trimmed() != "install ok installed " + v.toUtf8())
                        return fail("Ubuntu could not verify the installation.");
                    done();
                });
        proc->start("/usr/bin/pkexec", {"--disable-internal-agent", "/usr/bin/apt-get", "--yes",
                                        "--no-remove", "install", file});
    }
    bool installing() const { return active; }
};
