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
    w.length = 620;
    w.updateTimes(360.8);
    CHECK(w.time->text() == "06:00" && w.duration->text() == "10:20 / -4:20");
    w.length = 647;
    w.updateTimes(244);
    CHECK(w.duration->text() == "10:47 / -6:43");
    w.length = 7320;
    w.updateTimes(3600);
    CHECK(w.duration->text() == "2:02:00 / -1:02:00");
    w.updateTimes(7321);
    CHECK(w.duration->text() == "2:02:00 / -0:00");
    w.length = 0;
    w.updateTimes(0);
    CHECK(w.duration->text() == "--:-- / --:--");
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
    // Send pointer events through the window so hit testing and the player
    // event filter run, including on the OpenGL widget.
    auto mouse = [&](QEvent::Type type, QPoint point) {
        bool move = type == QEvent::MouseMove;
        QMouseEvent ev(type, point, point, w.mapToGlobal(point), move ? Qt::NoButton : Qt::LeftButton,
                       move || type == QEvent::MouseButtonRelease ? Qt::NoButton : Qt::LeftButton,
                       Qt::NoModifier);
        QApplication::sendEvent(w.windowHandle(), &ev);
    };
    auto press = [&](QEvent::Type type) {
        QPoint pt = w.video->geometry().center();
        mouse(type, pt);
        mouse(QEvent::MouseButtonRelease, pt);
    };
    auto doubleClick = [&](bool native) {
        press(QEvent::MouseButtonPress);
        wait(260);
        press(native ? QEvent::MouseButtonDblClick : QEvent::MouseButtonPress);
    };
    QApplication::setDoubleClickInterval(420);
    CHECK(w.windowFlags().testFlag(Qt::FramelessWindowHint));
    CHECK(w.titleBar->isVisible() && w.video->y() == w.titleBar->height());
    CHECK(w.titleBar->grab().toImage().pixelColor(50, 4) == QColor(Qt::black));
    auto holdAt = [&](QPoint point) {
        mouse(QEvent::MouseButtonPress, point);
        wait(200);
        if (w.boosting || w.e.flag("pause"))
            return false;
        if (!until([&] { return w.boosting && w.e.num("speed") == 2; }, 1500))
            return false;
        mouse(QEvent::MouseButtonRelease, point + QPoint(5, 5));
        wait(500);
        return !w.boosting && !w.e.flag("pause") && w.e.num("speed") == 1;
    };
    w.setRate(1.5);
    CHECK(holdAt(QPoint(90, 105)));
    doubleClick(true);
    CHECK(w.isFullScreen() && !w.titleBar->isVisible());
    CHECK(until([&] { return !w.bar->isVisible(); }, 1800));
    CHECK(!w.e.flag("pause") && w.video->geometry() == w.rect());
    CHECK(w.e.regions().isEmpty() && w.cursor().shape() == Qt::BlankCursor);
    grab("fullscreen");
    CHECK(holdAt(w.video->geometry().center()));
    mouse(QEvent::MouseMove, QPoint(76, 80));
    mouse(QEvent::MouseMove, QPoint(79, 81));
    CHECK(w.bar->isVisible() && w.cursor().shape() != Qt::BlankCursor);
    doubleClick(false);
    CHECK(!w.isFullScreen() && w.isMaximized() && w.titleBar->isVisible());
    press(QEvent::MouseButtonPress);
    CHECK(until([&] { return w.paused; }));
    w.list->click();
    w.notify("Volume");
    doubleClick(true);
    CHECK(w.isFullScreen() && !w.side->isVisible());
    CHECK(until([&] { return w.e.regions().isEmpty(); }, 1800));
    CHECK(w.e.flag("pause") && w.cursor().shape() == Qt::BlankCursor);
    QKeyEvent esc(QEvent::KeyPress, Qt::Key_Escape, Qt::NoModifier);
    QApplication::sendEvent(&w, &esc);
    CHECK(w.isMaximized() && w.titleBar->isVisible() && w.bar->isVisible());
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
    w.full->click();
    w.toggle();
    CHECK(until([&] { return !w.paused && !w.bar->isVisible(); }, 3000));
    CHECK(w.isFullScreen());
    w.fullscreen();
    CHECK(w.isMaximized());
    w.showNormal();
    w.resize(670, 396);
    w.showBar();
    grab("compact");
    CHECK(w.duration->width() >= w.duration->sizeHint().width());
    CHECK(w.seek->width() > 0);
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
