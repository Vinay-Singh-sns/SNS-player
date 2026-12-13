#define SNS_TEST
#include "../app/main.cpp"
#include <cstdlib>
#define CHECK(x)                                                                                        \
    do {                                                                                                \
        if (!(x)) {                                                                                     \
            qCritical() << "FAIL" << __LINE__ << #x;                                                    \
            return 1;                                                                                   \
        }                                                                                               \
        qInfo() << "PASS" << #x;                                                                        \
    } while (false)
static void wait(int ms) {
    QEventLoop loop;
    QTimer::singleShot(ms, &loop, &QEventLoop::quit);
    loop.exec();
}
static bool until(std::function<bool()> ok, int ms = 5000) {
    QElapsedTimer t;
    t.start();
    while (!ok() && t.elapsed() < ms)
        wait(20);
    return ok();
}
int main(int argc, char **argv) {
    QTemporaryDir config;
    if (argc < 2 || !config.isValid())
        return 2;
    qputenv("XDG_CONFIG_HOME", config.path().toUtf8());
    qputenv("SNS_SILENT", "1");
    qputenv("SNS_TEST_NO_INSTALL", "1");
    QApplication::setAttribute(Qt::AA_ShareOpenGLContexts);
    QApplication app(argc, argv);
    setlocale(LC_NUMERIC, "C");
    app.setStyle("Fusion");
    app.setStyleSheet(theme);
    app.setWindowIcon(QIcon("app/sns-player.svg"));
    auto input = QFileInfo(argv[1]).absoluteFilePath();
    Player w;
    w.show();
    wait(120);
    auto grab = [&](QString name) {
        wait(140);
        if (qEnvironmentVariableIsSet("SNS_PREVIEW"))
            w.grab().save(qEnvironmentVariable("SNS_PREVIEW") + "/" + name + ".png");
    };
    grab("home");
    w.start({input});
    CHECK(until([&] { return w.loaded && w.position > 0; }));
    qInfo() << "Renderer" << (w.e.gpu ? "OpenGL" : "software") << "decoder" << w.e.get("hwdec-current");
    if (qEnvironmentVariableIsSet("SNS_REQUIRE_GL"))
        CHECK(w.e.gpu);
    CHECK(w.isMaximized() && !w.side->isVisible());
    CHECK(w.e.num("width") > 0 && w.e.num("container-fps") > 0);
    CHECK(!w.e.flag("pause") && w.e.num("speed") == 1);
    CHECK(w.e.get("sid") == "no" || w.e.get("sid").isEmpty());
    int frames = w.e.frames;
    double p = w.e.num("time-pos");
    wait(1600);
    qInfo() << "Source fps" << w.e.num("container-fps") << "presentations" << w.e.frames - frames
            << "elapsed media seconds" << w.e.num("time-pos") - p << "mpv drops"
            << w.e.num("frame-drop-count");
    CHECK(w.e.frames - frames >= 5 && w.e.num("time-pos") > p + .7);
    CHECK(!w.bar->isVisible());
    w.toggle();
    CHECK(until([&] { return w.paused; }));
    grab("paused");
    w.list->click();
    CHECK(w.side->isVisible() && w.list->isChecked());
    grab("list");
    w.filter->setText("impossible match");
    CHECK(w.items->item(0)->isHidden());
    w.list->click();
    CHECK(!w.side->isVisible());
    w.more();
    grab("more");
    w.dismiss();
    w.settings();
    grab("settings");
    w.dismiss();
    w.captions();
    grab("captions");
    w.dismiss();
    w.adjust();
    grab("sync");
    w.dismiss();
    w.details();
    grab("info");
    w.dismiss();
    w.setRate(1.5);
    CHECK(until([&] { return w.e.num("speed") == 1.5; }));
    w.setRate(1);
    w.jump(5.3);
    CHECK(until([&] { return qAbs(w.e.num("time-pos") - 5.3) < .4; }));
    wait(240);
    w.checkpoint();
    Preferences saved;
    CHECK(saved.recent.contains(input) && saved.resume.value(input).toDouble() > 4);
    w.fullscreen();
    w.toggle();
    CHECK(until([&] { return !w.paused && !w.bar->isVisible(); }, 3000));
    CHECK(w.isFullScreen());
    w.fullscreen();
    CHECK(w.isMaximized());
    w.showNormal();
    w.resize(670, 396);
    w.showBar();
    grab("compact");
    w.miniMode();
    CHECK(w.mini && !w.bar->isVisible());
    w.miniMode();
    w.stop();
    CHECK(!w.loaded && w.home->isVisible());
    w.openFiles({input});
    CHECK(until([&] { return w.loaded && w.position > 4; }));
    w.stop();
    CHECK(Updater::validVersion("2.0.15") && !Updater::validVersion("latest"));
    CHECK(Updater::safe(QUrl("https://github.com/a")) && !Updater::safe(QUrl("http://github.com")) &&
          !Updater::safe(QUrl("https://github.com.example.org")));
    Updater u(&app);
    QString outcome;
    u.fail = [&](auto reason) { outcome = reason; };
    u.stage("invalid", "hash");
    CHECK(outcome.contains("verification failed"));
    if (argc > 2) {
        CHECK(!Updater::metadata(argv[2]).isEmpty());
    }
    w.close();
    return 0;
}
