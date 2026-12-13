#pragma once
#include <QtCore>
inline QString suffix(const QString &file) {
    return QFileInfo(file).suffix().toLower();
}
inline bool subtitle(QString file) {
    return QStringList{"srt", "vtt", "ass", "ssa"}.contains(suffix(file));
}
inline bool movie(QString file) {
    static const auto exts =
        QString("mp4 mkv webm avi mov m4v mpg mpeg ts m2ts mts ogv wmv asf flv 3gp 3g2 vob qt mjpeg "
                "mjpg divx f4v mxf m2v ogm dav hevc h264 h265 av1 rm rmvb y4m dv")
            .split(' ');
    return exts.contains(suffix(file));
}
inline QStringList scan(QStringList args, bool siblings) {
    QStringList result;
    QCollator collator(QLocale::English);
    collator.setNumericMode(true);
    collator.setCaseSensitivity(Qt::CaseInsensitive);
    for (auto name : args) {
        QFileInfo fi(name);
        if (!fi.exists())
            continue;
        if (fi.isDir() || siblings) {
            QDirIterator it(siblings ? fi.absolutePath() : fi.absoluteFilePath(), QDir::Files,
                            siblings ? QDirIterator::NoIteratorFlags : QDirIterator::Subdirectories);
            QStringList tracks;
            while (it.hasNext()) {
                auto f = it.next();
                if (movie(f))
                    tracks << f;
            }
            if (siblings && !tracks.contains(fi.absoluteFilePath()))
                tracks << fi.absoluteFilePath();
            std::sort(tracks.begin(), tracks.end(),
                      [&](const auto &a, const auto &b) { return collator.compare(a, b) < 0; });
            result += tracks;
        } else if (suffix(name) == "m3u" || suffix(name) == "m3u8") {
            QFile list(name);
            if (!list.open(QFile::ReadOnly))
                continue;
            while (!list.atEnd()) {
                auto line = QString::fromUtf8(list.readLine()).trimmed();
                if (line.isEmpty() || line.startsWith('#'))
                    continue;
                QUrl u(line);
                if (!u.scheme().isEmpty()) {
                    if (!u.isLocalFile() || (!u.host().isEmpty() && u.host() != "localhost"))
                        continue;
                    line = u.path();
                }
                QFileInfo item(fi.absoluteDir(), line);
                if (item.isFile() && movie(line))
                    result << item.absoluteFilePath();
            }
        } else if (fi.isFile() && !subtitle(name))
            result << fi.absoluteFilePath();
    }
    result.removeDuplicates();
    return result;
}
struct Preferences {
    QString path = QStandardPaths::writableLocation(QStandardPaths::GenericConfigLocation) +
                   "/sns-player/settings.json";
    QStringList recent;
    QJsonObject data, resume;
    bool remember = true;
    Preferences() {
        QFile f(path);
        if (!f.exists())
            f.setFileName(QFileInfo(path).absolutePath() + "/../luma-player/settings.json");
        if (f.open(QFile::ReadOnly)) {
            data = QJsonDocument::fromJson(f.readAll()).object();
            remember = data["remember"].toBool(true);
            if (remember) {
                resume = data["resume"].toObject();
                for (auto item : data["recent"].toArray())
                    if (item.isString())
                        recent << item.toString();
            }
        }
    }
    void save(int volume) {
        data["remember"] = remember;
        data["volume"] = volume;
        data["resume"] = resume;
        data["recent"] = QJsonArray::fromStringList(recent);
        QDir().mkpath(QFileInfo(path).absolutePath());
        QSaveFile f(path);
        if (f.open(QFile::WriteOnly)) {
            f.setPermissions(QFileDevice::ReadOwner | QFileDevice::WriteOwner);
            f.write(QJsonDocument(data).toJson());
            f.commit();
        }
    }
};
