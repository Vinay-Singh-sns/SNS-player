#ifndef SNS_VERSION
#define SNS_VERSION "2.0.0"
#endif
#ifndef SNS_ARCH
#define SNS_ARCH "amd64"
#endif
#include "files.hpp"
#include "glass.hpp"
#include "update.hpp"
#include "video.hpp"

class Player final : public QWidget {
  public:
    Engine e;
    Preferences prefs;
    QWidget *video = nullptr;
    QFrame *titleBar = new QFrame(this);
    QLabel *caption = label("");
    QPushButton *maximizeButton = nullptr;
    bool boosting = false;
    QElapsedTimer pressAge;
    QPoint firstPress, lastPointer;
    static constexpr int titleHeight = 34;
    int headerHeight() const { return isFullScreen() ? 0 : titleHeight; }
    void toggleMaximized() {
        if (isMaximized())
            showNormal();
        else
            showMaximized();
    }
    void buildTitleBar() {
        titleBar->setObjectName("windowHeader");
        titleBar->setStyleSheet("QFrame#windowHeader { background: black; border: none; }"
                                "QFrame#windowHeader QLabel { color: #dedede; font-size: 13px; }"
                                "QFrame#windowHeader QPushButton { border-radius: 6px; }"
                                "QPushButton#closeWindow:hover { background: #bb3636; }");
        auto logo = label("");
        logo->setPixmap(windowIcon().pixmap(20, 20));
        logo->setAttribute(Qt::WA_TransparentForMouseEvents);
        auto layout = row(1);
        layout->setContentsMargins(10, 2, 5, 2);
        titleBar->setLayout(layout);
        layout->addWidget(logo);
        layout->addStretch();
        auto small = button("minimize", "Minimize", [this] { showMinimized(); });
        maximizeButton = button("maximize", "Maximize", [this] { toggleMaximized(); });
        auto quit = button("close", "Close window", [this] { close(); }, "", "closeWindow");
        for (auto b : {small, maximizeButton, quit}) {
            b->setFixedSize(35, 28);
            b->setIconSize({17, 17});
            layout->addWidget(b);
        }
        caption->setParent(titleBar);
        caption->setAlignment(Qt::AlignCenter);
        caption->setAttribute(Qt::WA_TransparentForMouseEvents);
        connect(this, &QWidget::windowTitleChanged, this, [this] { updateTitle(); });
        updateTitle();
    }
    void updateTitle() {
        caption->setGeometry(116, 0, qMax(0, width() - 232), titleHeight);
        caption->setText(
            caption->fontMetrics().elidedText(windowTitle(), Qt::ElideMiddle, caption->width()));
        maximizeButton->setIcon(glyph(isMaximized() ? "restore" : "maximize"));
        QString text = isMaximized() ? "Restore" : "Maximize";
        maximizeButton->setToolTip(text);
        maximizeButton->setAccessibleName(text);
    }
    void changeEvent(QEvent *ev) override {
        QWidget::changeEvent(ev);
        if (ev->type() == QEvent::WindowStateChange && maximizeButton && video) {
            arrange();
            if (full) {
                full->setIcon(glyph(isFullScreen() ? "unfull" : "full"));
                full->setToolTip(isFullScreen() ? "Exit fullscreen  ·  F" : "Fullscreen  ·  F");
            }
        }
    }
    Landscape *home = new Landscape(this);
    Glass *welcome = new Glass(home), *bar = new Glass(this), *side = new Glass(this), *sheet = nullptr,
          *toast = new Glass(this);
    QLabel *note = label(""), *time = label("00:00"), *duration = label("00:00"), *count = label(""),
           *percent = label("");
    QPushButton *play, *sound, *list, *full = nullptr, *speed, *cc, *shuffle, *loop;
    QLineEdit *filter = new QLineEdit;
    QListWidget *items = new QListWidget;
    Scrub *seek = new Scrub(100000, "Position"), *volume = new Scrub(100, "Volume");
    QString file, external, mode = "Fit";
    QStringList queue, past, bag;
    bool loaded = false, mini = false, paused = false, finished = false, random = false, wasMax = false,
         restoreMax = false, muted = false;
    double position = 0, length = 0, rate = 1, ab = -1;
    int repeat = 0, sequence = 0, angle = 0;
    QTimer idle, click, hold, fade, tick, save, dragSeek;
    QPointer<Updater> updater;
    QVBoxLayout *body = nullptr;
    int panelWidth = 298;
    bool centered = false;
    QPoint anchor;
    Player() {
        setWindowFlag(Qt::FramelessWindowHint);
        setAutoFillBackground(true);
        setWindowTitle("SNS Player");
        setMinimumSize(670, 396);
        resize(1080, 660);
        setMouseTracking(true);
        setAcceptDrops(true);
        QPalette pal = palette();
        pal.setColor(QPalette::Window, Qt::black);
        pal.setColor(QPalette::Highlight, QColor("#636366"));
        setPalette(pal);
        e.events = [this] { events(); };
        e.regions = [this] {
            QList<QRect> areas;
            for (auto pane : {bar, side, sheet, toast})
                if (pane && pane->isVisible())
                    areas << pane->geometry().translated(-video->pos());
            return areas;
        };
        if (useOpenGL())
            video = new GLVideo(e, this);
        if (!video)
            video = new RasterVideo(e, this);
        video->setMouseTracking(true);
        video->lower();
        buildBar();
        buildList();
        buildTitleBar();
        buildHome();
        auto messageLayout = new QVBoxLayout(toast);
        messageLayout->setContentsMargins(18, 10, 18, 10);
        messageLayout->addWidget(note);
        idle.setSingleShot(true);
        idle.setTimerType(Qt::PreciseTimer);
        click.setTimerType(Qt::PreciseTimer);
        click.setSingleShot(true);
        hold.setSingleShot(true);
        hold.setTimerType(Qt::PreciseTimer);
        connect(&hold, &QTimer::timeout, this, [this] {
            if (!loaded || finished || e.flag("pause"))
                return;
            boosting = true;
            setRate(2);
            notify("2×");
        });
        fade.setSingleShot(true);
        dragSeek.setSingleShot(true);
        connect(&idle, &QTimer::timeout, this, [this] {
            if (!loaded || (paused && !isFullScreen()) || sheet || side->isVisible())
                return;
            if (QApplication::activeModalWidget() || volume->isSliderDown() || seek->isSliderDown()) {
                idle.start(1000);
                return;
            }
            lastPointer = QCursor::pos();
            bar->hide();
            subtitleMargin(false);
            toast->hide();
            QToolTip::hideText();
            setCursor(Qt::BlankCursor);
            video->update();
        });
        connect(&click, &QTimer::timeout, this, [this] { toggle(); });
        connect(&fade, &QTimer::timeout, this, [this] {
            toast->hide();
            video->update();
        });
        connect(&tick, &QTimer::timeout, this, [this] { refresh(); });
        tick.start(160);
        connect(&save, &QTimer::timeout, this, [this] {
            if (loaded && !paused)
                checkpoint();
        });
        save.start(10000);
        connect(&dragSeek, &QTimer::timeout, this, [this] {
            if (seek->isSliderDown())
                jump(seek->value() * length / seek->maximum(), false);
        });
        qApp->installEventFilter(this);
    }
    ~Player() override {
        qApp->removeEventFilter(this);
        e.events = nullptr;
        delete video;
    }
    void start(QStringList files) {
        if (!e.ctx) {
            delete video;
            video = new RasterVideo(e, this);
            arrange();
            video->lower();
            video->show();
            video->setMouseTracking(true);
        }
        if (!files.isEmpty())
            openFiles(files);
    }
    void buildHome() {
        if (welcome->layout()) {
            delete welcome;
            welcome = new Glass(home);
        }
        auto col = new QVBoxLayout(welcome);
        col->setContentsMargins(28, 26, 28, 26);
        col->setSpacing(14);
        auto top = row(11);
        auto logo = label("");
        logo->setPixmap(windowIcon().pixmap(44, 44));
        top->addWidget(logo);
        top->addWidget(label("SNS Player", "hero"));
        top->addStretch();
        top->addWidget(button("more", "More options", [this] { more(); }));
        col->addLayout(top);
        auto choices = row(10);
        auto open = button("file", "Open video", [this] { browse(); }, "  Open video", "primary");
        open->setFixedHeight(44);
        auto folder =
            button("open", "Open folder", [this] { browse(false, true); }, "  Open folder", "soft");
        folder->setFixedHeight(44);
        choices->addWidget(open, 1);
        choices->addWidget(folder, 1);
        col->addLayout(choices);
        if (prefs.recent.isEmpty())
            col->addWidget(label("Drop videos or a folder here to start watching", "muted"));
        else {
            col->addSpacing(4);
            col->addWidget(label("RECENT VIDEOS", "eyebrow"));
            for (auto path : prefs.recent.mid(0, 3)) {
                auto name = fontMetrics().elidedText(titleOf(path), Qt::ElideMiddle, 312);
                col->addWidget(button(
                    "clock", path, [=] { openFiles({path}); }, "   " + name.replace("&", "&&"), "row"));
            }
        }
        welcome->show();
        arrange();
    }
    void updateTimes(double elapsed) {
        time->setText(clockText(elapsed));
        if (length <= 0) {
            duration->setText("--:-- / --:--");
            return;
        }
        // Subtract displayed seconds so the two readings always add up.
        const int left = qMax(0, int(length) - int(elapsed));
        QString remaining = clockText(left);
        if (remaining.startsWith('0'))
            remaining.remove(0, 1);
        duration->setText(clockText(length) + " / -" + remaining);
    }
    void buildBar() {
        duration->setAccessibleName("Total duration and time remaining");
        auto col = new QVBoxLayout(bar);
        col->setContentsMargins(17, 9, 17, 11);
        col->setSpacing(3);
        auto upper = row(12);
        upper->addWidget(time);
        upper->addWidget(seek, 1);
        upper->addWidget(duration);
        col->addLayout(upper);
        auto lower = row(0);
        col->addLayout(lower);
        auto left = row(6);
        lower->addLayout(left, 1);
        sound = button("sound", "Mute  ·  M", [this] { mute(); });
        left->addWidget(sound);
        volume->setValue(prefs.data["volume"].toInt(75));
        connect(volume, &QSlider::valueChanged, this, [this] {
            muted = false;
            setVolume();
        });
        setVolume();
        left->addWidget(volume);
        left->addWidget(percent);
        left->addStretch();
        auto center = row(6);
        lower->addLayout(center);
        center->addWidget(button("prev", "Previous video", [this] { step(-1); }));
        center->addWidget(button("back", "Back 10 seconds", [this] { skip(-10); }));
        play = button("pause", "Play or pause", [this] { toggle(); }, "", "primary");
        play->setFixedSize(46, 46);
        play->setStyleSheet("border-radius:23px;");
        play->setIconSize({24, 24});
        center->addWidget(play);
        center->addWidget(button("forward", "Forward 10 seconds", [this] { skip(10); }));
        center->addWidget(button("next", "Next video", [this] { step(1); }));
        auto right = row(3);
        lower->addLayout(right, 1);
        right->addStretch();
        speed = button("", "Playback speed", [this] { speeds(); }, "1×", "soft");
        cc = button("cc", "Captions  ·  V", [this] { captions(); });
        list = button("list", "Show playlist  ·  P", [this] { toggleList(); });
        list->setCheckable(true);
        full = button("full", "Fullscreen  ·  F", [this] { fullscreen(); });
        for (auto b : {speed, cc, button("tune", "Settings", [this] { settings(); }), list,
                       button("more", "More options", [this] { more(); }), full})
            right->addWidget(b);
        connect(seek, &QSlider::sliderMoved, this, [this](int v) {
            updateTimes(v * length / seek->maximum());
            if (!dragSeek.isActive())
                dragSeek.start(100);
        });
        connect(seek, &QSlider::sliderReleased, this, [this] {
            dragSeek.stop();
            jump(seek->value() * length / seek->maximum());
            showBar();
        });
    }
    void buildList() {
        auto col = new QVBoxLayout(side);
        col->setContentsMargins(15, 13, 15, 14);
        col->setSpacing(9);
        auto head = row(8);
        head->addWidget(label("Playlist", "title"));
        head->addWidget(count);
        head->addStretch();
        head->addWidget(button("plus", "Add videos", [this] { browse(true); }));
        head->addWidget(button("close", "Close playlist", [this] { toggleList(); }));
        col->addLayout(head);
        filter->setPlaceholderText("Search playlist");
        filter->setClearButtonEnabled(true);
        col->addWidget(filter);
        items->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
        items->setTextElideMode(Qt::ElideMiddle);
        items->setDragDropMode(QAbstractItemView::InternalMove);
        items->setDefaultDropAction(Qt::MoveAction);
        items->setUniformItemSizes(true);
        items->setFocusPolicy(Qt::NoFocus);
        col->addWidget(items, 1);
        connect(filter, &QLineEdit::textChanged, this, [this] { search(); });
        connect(filter, &QLineEdit::returnPressed, this, [this] {
            for (int i = 0; i < items->count(); i++)
                if (!items->item(i)->isHidden()) {
                    load(queue[i]);
                    filter->clearFocus();
                    break;
                }
        });
        connect(items, &QListWidget::itemClicked, this, [this](auto item) {
            auto path = item->data(Qt::UserRole).toString();
            QTimer::singleShot(0, this, [=] { load(path); });
        });
        connect(items->model(), &QAbstractItemModel::rowsMoved, this, [this] {
            queue.clear();
            for (int i = 0; i < items->count(); i++)
                queue << items->item(i)->data(Qt::UserRole).toString();
            past.clear();
            bag.clear();
        });
        items->setContextMenuPolicy(Qt::CustomContextMenu);
        connect(items, &QListWidget::customContextMenuRequested, this, [this](QPoint p) {
            auto it = items->itemAt(p);
            if (!it)
                return;
            auto path = it->data(Qt::UserRole).toString();
            panel("Playlist item");
            option("play", "Play", [=] { load(path); });
            option("open", "Show in folder", [=] { reveal(path); });
            option("close", "Remove from list", [=] {
                queue.removeAll(path);
                past.clear();
                bag.clear();
                fillList();
            });
            place();
        });
        auto foot = row();
        shuffle = button("shuffle", "Shuffle", [this] {
            random = !random;
            past.clear();
            bag.clear();
            notify(random ? "Shuffle on" : "Shuffle off");
        });
        shuffle->setCheckable(true);
        loop = button("repeat", "Repeat", [this] {
            repeat = (repeat + 1) % 3;
            loop->setChecked(repeat > 0);
            notify(QStringList{"Repeat off", "Repeat all", "Repeat one"}[repeat]);
        });
        loop->setCheckable(true);
        foot->addWidget(shuffle);
        foot->addWidget(loop);
        foot->addStretch();
        foot->addWidget(button("save", "Save playlist", [this] { exportList(); }));
        foot->addWidget(button(
            "", "Clear playlist",
            [this] {
                queue.clear();
                past.clear();
                bag.clear();
                fillList();
            },
            "Clear", "soft"));
        col->addLayout(foot);
    }
    void search() {
        for (int i = 0; i < items->count(); ++i)
            items->item(i)->setHidden(
                !items->item(i)->text().contains(filter->text(), Qt::CaseInsensitive));
    }
    void fillList() {
        items->clear();
        count->setText(QString::number(queue.size()));
        if (!side->isVisible())
            return;
        for (auto &path : queue) {
            auto it = new QListWidgetItem(titleOf(path), items);
            it->setData(Qt::UserRole, path);
            it->setToolTip(path);
            if (path == file) {
                it->setIcon(glyph("play"));
                items->setCurrentItem(it);
            }
        }
        search();
        if (items->currentItem())
            items->scrollToItem(items->currentItem(), QAbstractItemView::PositionAtCenter);
    }
    void exportList() {
        auto path =
            QFileDialog::getSaveFileName(this, "Save playlist", "Playlist.m3u8", "Playlist (*.m3u8)");
        if (path.isEmpty())
            return;
        QSaveFile f(path);
        auto text = ("#EXTM3U\n" + queue.join("\n") + "\n").toUtf8();
        if (!f.open(QFile::WriteOnly) || f.write(text) != text.size() || !f.commit())
            notify("Could not save playlist");
    }
    void toggleList() {
        if (file.isEmpty())
            return;
        if (mini)
            miniMode();
        bool show = !side->isVisible();
        side->setVisible(show);
        list->setChecked(show);
        auto tip = QString(show ? "Hide" : "Show") + " playlist  ·  P";
        list->setToolTip(tip);
        list->setAccessibleName(tip);
        filter->clear();
        fillList();
        showBar();
        video->update();
    }
    void arrange() {
        const int top = headerHeight();
        titleBar->setVisible(top != 0);
        titleBar->setGeometry(0, 0, width(), top);
        updateTitle();
        const QRect content = rect().adjusted(0, top, 0, 0);
        video->setGeometry(content);
        home->setGeometry(content);
        int h = welcome->sizeHint().height();
        welcome->setGeometry(qMax(14, width() / 10), (home->height() - h) / 2, 458, h);
        bool compact = width() < 820;
        volume->setFixedWidth(compact ? 58 : 96);
        percent->setVisible(!compact);
        speed->setFixedWidth(58);
        int margin = compact ? 7 : 16, w = qMin(1240, width() - margin * 2);
        bar->setGeometry((width() - w) / 2, height() - margin - 94, w, 94);
        int sw = qBound(300, width() / 4, 380);
        side->setGeometry(width() - margin - sw, top + margin, sw, bar->y() - top - margin - 10);
        if (sheet)
            place();
        toast->adjustSize();
        toast->move((width() - toast->width()) / 2, headerHeight() + 22);
    }
    void resizeEvent(QResizeEvent *) override {
        arrange();
        if (loaded && bar->isVisible())
            subtitleMargin(true);
    }
    void subtitleMargin(bool showing) {
        if (loaded)
            e.set("sub-margin-y",
                  showing ? qMin(300, int(720.0 * (height() - bar->y() + 10) / height())) : 32);
    }
    void showBar() {
        unsetCursor();
        if (file.isEmpty())
            return;
        if (!mini && !bar->isVisible()) {
            bar->show();
            subtitleMargin(true);
            video->update();
        }
        idle.start(1000);
    }
    void notify(QString what) {
        note->setText(fontMetrics().elidedText(what, Qt::ElideRight, width() - 80));
        toast->adjustSize();
        toast->move((width() - toast->width()) / 2, headerHeight() + 22);
        toast->show();
        toast->raise();
        fade.start(1800);
        video->update();
    }
    void checkpoint() {
        if (loaded && prefs.remember) {
            prefs.resume.remove(file);
            if (!finished && position > 4 && (length <= 0 || position < length - 3))
                prefs.resume[file] = position;
            while (prefs.resume.size() > 200)
                prefs.resume.remove(prefs.resume.keys().first());
        }
        prefs.save(volume->value());
    }
    void browse(bool append = false, bool folder = false) {
        QString root = QFileInfo(file).absolutePath();
        QStringList files;
        if (folder) {
            auto dir = QFileDialog::getExistingDirectory(this, "Open folder", root);
            if (!dir.isEmpty())
                files << dir;
        } else
            files = QFileDialog::getOpenFileNames(
                this, "Open videos", root,
                "Videos and playlists (*.mp4 *.mkv *.avi *.mov *.webm *.m4v *.m3u *.m3u8 *.ts *.mpg "
                "*.mpeg *.wmv *.flv *.ogv);;All files (*)");
        if (!files.isEmpty())
            openFiles(files, append);
        else
            showBar();
    }
    void openFiles(QStringList paths, bool append = false) {
        if (updater && updater->installing())
            return;
        if (sheet)
            dismiss();
        QString sub;
        for (auto p : QStringList(paths))
            if (subtitle(p)) {
                sub = QFileInfo(p).absoluteFilePath();
                paths.removeAll(p);
                break;
            }
        if (paths.isEmpty()) {
            if (!file.isEmpty() && !sub.isEmpty())
                addSub(sub);
            return;
        }
        int seq = ++sequence;
        bool neighbors =
            !append && paths.size() == 1 && movie(paths.first()) && QFileInfo(paths.first()).isFile();
        if (!append) {
            if (side->isVisible())
                toggleList();
            if (!mini && !isFullScreen())
                showMaximized();
        }
        past.clear();
        bag.clear();
        if (neighbors) {
            queue = QStringList{QFileInfo(paths.first()).absoluteFilePath()};
            load(queue.first(), sub);
        }
        auto work = new QFutureWatcher<QStringList>(this);
        connect(work, &QFutureWatcher<QStringList>::finished, this, [=] {
            auto found = work->result();
            work->deleteLater();
            if (seq != sequence)
                return;
            if (found.isEmpty()) {
                notify("No playable files found");
                return;
            }
            if (!append)
                queue.clear();
            queue += found;
            queue.removeDuplicates();
            if (!neighbors && (!append || file.isEmpty()))
                load(found.first(), sub);
            fillList();
        });
        work->setFuture(QtConcurrent::run([=] { return scan(paths, neighbors); }));
    }
    void load(QString path, QString sub = "", bool resume = true) {
        if (updater && updater->installing())
            return;
        if (!QFileInfo(path).isFile()) {
            notify("File unavailable");
            return;
        }
        cancelGesture();
        checkpoint();
        file = path;
        external = sub;
        loaded = finished = paused = false;
        position = length = 0;
        updateTimes(0);
        ab = -1;
        home->hide();
        showBar();
        setWindowTitle(titleOf(path) + "  —  SNS Player");
        e.set("pause", "no");
        e.set("sid", "no");
        e.set("ab-loop-a", "no");
        e.set("ab-loop-b", "no");
        e.set("start", resume && prefs.remember ? prefs.resume.value(file).toDouble() : 0);
        e.command({"loadfile", file, "replace"}, 1);
        fillList();
    }
    void stop() {
        if (sheet)
            dismiss();
        ++sequence;
        checkpoint();
        cancelGesture();
        if (mini)
            miniMode();
        if (isFullScreen())
            fullscreen();
        if (side->isVisible())
            toggleList();
        file.clear();
        loaded = false;
        e.command({"stop"});
        bar->hide();
        subtitleMargin(false);
        unsetCursor();
        setWindowTitle("SNS Player");
        buildHome();
        home->show();
    }
    void step(int dir, bool automatic = false) {
        if (queue.isEmpty()) {
            if (automatic)
                end();
            return;
        }
        if (automatic && repeat == 2) {
            jump(0);
            e.set("pause", "no");
            return;
        }
        int i = queue.indexOf(file);
        if (random && queue.size() > 1) {
            if (dir < 0 && !past.isEmpty()) {
                bag << file;
                load(past.takeLast());
                return;
            }
            if (bag.isEmpty()) {
                if (automatic && !repeat && past.size() >= queue.size() - 1) {
                    end();
                    return;
                }
                bag = queue;
                bag.removeAll(file);
                past.clear();
                std::shuffle(bag.begin(), bag.end(), *QRandomGenerator::global());
            }
            past << file;
            load(bag.takeLast(), "", !automatic);
            return;
        }
        if (automatic && i == queue.size() - 1 && !repeat) {
            end();
            return;
        }
        load(queue[(i + dir + queue.size()) % queue.size()], "", !automatic);
    }
    void end() {
        cancelGesture();
        finished = true;
        updateTimes(length);
        paused = true;
        checkpoint();
        showBar();
        notify("Playback finished  ·  Space to replay");
    }
    void events() {
        while (auto ev = mpv_wait_event(e.mp, 0)) {
            if (ev->event_id == MPV_EVENT_NONE)
                break;
            if (ev->event_id == MPV_EVENT_FILE_LOADED && !file.isEmpty() && e.get("path") == file) {
                loaded = true;
                subtitleMargin(bar->isVisible());
                length = e.num("duration");
                if (!external.isEmpty())
                    addSub(external);
                if (prefs.remember) {
                    prefs.recent.removeAll(file);
                    prefs.recent.prepend(file);
                    prefs.recent = prefs.recent.mid(0, 20);
                }
                refresh();
                showBar();
            }
            if (ev->event_id == MPV_EVENT_END_FILE) {
                auto data = static_cast<mpv_event_end_file *>(ev->data);
                if (data->reason == MPV_END_FILE_REASON_ERROR && !file.isEmpty()) {
                    QString why = mpv_error_string(data->error);
                    stop();
                    notify("Playback failed · " + why);
                }
            }
            if (ev->event_id == MPV_EVENT_COMMAND_REPLY && ev->reply_userdata == 2)
                notify(ev->error < 0 ? "Could not save frame" : "Frame saved");
        }
    }
    void refresh() {
        if (!loaded)
            return;
        position = e.num("time-pos");
        length = e.num("duration");
        bool state = e.flag("pause");
        if (state != paused) {
            if (state && boosting)
                cancelGesture();
            paused = state;
            showBar();
        }
        if (!finished && e.flag("eof-reached") && !e.flag("seeking")) {
            step(1, true);
            return;
        }
        if (!bar->isVisible())
            return;
        if (!seek->isSliderDown()) {
            updateTimes(finished ? length : position);
            seek->setValue(length > 0 ? int(position / length * seek->maximum()) : 0);
        }
        QString symbol = paused ? "play" : "pause";
        if (play->property("symbol").toString() != symbol) {
            play->setIcon(glyph(symbol, true));
            play->setProperty("symbol", symbol);
        }
    }
    void toggle() {
        if (!loaded)
            return;
        if (finished) {
            jump(0);
            e.set("pause", "no");
        } else
            e.command({"cycle", "pause"});
        showBar();
    }
    void jump(double t, bool exact = true) {
        if (!loaded)
            return;
        finished = false;
        position = qBound(0., t, length > 0 ? length : qMax(0., t));
        if (!seek->isSliderDown())
            updateTimes(position);
        e.command({"seek", QString::number(position, 'f', 4),
                   exact ? "absolute+exact" : "absolute+keyframes"});
    }
    void skip(double delta) {
        jump(position + delta);
        showBar();
    }
    void setVolume() {
        e.set("volume", volume->value());
        e.set("mute", muted ? "yes" : "no");
        percent->setText(QString::number(volume->value()) + "%");
        sound->setIcon(glyph(muted || !volume->value() ? "mute" : "sound"));
    }
    void mute() {
        muted = !muted;
        setVolume();
        showBar();
    }
    void cancelGesture() {
        click.stop();
        hold.stop();
        if (boosting) {
            boosting = false;
            setRate(1);
            if (note->text() == "2×") {
                toast->hide();
                video->update();
            }
        }
    }
    void setRate(double v) {
        if (boosting && v != 2)
            return;
        rate = qBound(.25, v, 3.);
        e.set("speed", rate);
        speed->setText(QString::number(rate) + "×");
        showBar();
    }
    void mark() {
        if (ab < 0) {
            ab = position;
            e.set("ab-loop-a", ab);
            notify("Loop starts at " + clockText(ab));
        } else if (ab <= position && ab < 1e8) {
            e.set("ab-loop-b", position);
            ab = 1e8;
            notify("Loop ends at " + clockText(position));
        } else {
            ab = -1;
            e.set("ab-loop-a", "no");
            e.set("ab-loop-b", "no");
            notify("Loop cleared");
        }
    }
    void dismiss() {
        if (updater && updater->installing())
            return;
        if (updater) {
            updater->deleteLater();
            updater = nullptr;
        }
        if (sheet) {
            sheet->hide();
            sheet->deleteLater();
            sheet = nullptr;
            body = nullptr;
            video->update();
        }
        showBar();
    }
    void panel(QString heading, int width = 298, bool middle = false, QPoint at = {}) {
        dismiss();
        panelWidth = width;
        centered = middle;
        anchor = at;
        sheet = new Glass(file.isEmpty() ? static_cast<QWidget *>(home) : this);
        auto layout = new QVBoxLayout(sheet);
        layout->setContentsMargins(11, 9, 11, 11);
        layout->setSpacing(6);
        auto top = row();
        top->addSpacing(10);
        top->addWidget(label(heading, "title"));
        top->addStretch();
        top->addWidget(button("close", "Close", [this] { dismiss(); }));
        layout->addLayout(top);
        auto scroll = new QScrollArea;
        scroll->setWidgetResizable(true);
        scroll->setFrameShape(QFrame::NoFrame);
        scroll->setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
        auto content = new QWidget;
        body = new QVBoxLayout(content);
        body->setContentsMargins(0, 0, 0, 0);
        body->setSpacing(2);
        body->setSizeConstraint(QLayout::SetMinAndMaxSize);
        scroll->setWidget(content);
        content->setAutoFillBackground(false);
        scroll->viewport()->setAutoFillBackground(false);
        layout->addWidget(scroll);
    }
    void place() {
        if (!sheet)
            return;
        const int top = file.isEmpty() ? 0 : headerHeight();
        const int base = sheet->parentWidget()->height();
        int w = qMin(width() - 24, panelWidth),
            bottom = file.isEmpty() || mini ? base - 16 : bar->y() - 10;
        int maxH = (centered ? base - 12 : bottom) - top - 12;
        int h = qMin(maxH, body->sizeHint().height() + 67);
        int x = centered ? (width() - w) / 2
                         : (file.isEmpty() || mini ? width() - w - 16 : bar->geometry().right() + 1 - w),
            y = centered ? (base + top - h) / 2 : bottom - h;
        if (side->isVisible() && !centered && side->x() > w + 22)
            x = side->x() - w - 10;
        if (!anchor.isNull()) {
            x = qBound(10, anchor.x(), width() - 10 - w);
            y = qBound(top + 10, anchor.y(), base - 10 - h);
        }
        if (file.isEmpty() && !centered && anchor.isNull())
            y = 16;
        sheet->setGeometry(x, y, w, h);
        sheet->show();
        sheet->raise();
        video->update();
    }
    void option(QString icon, QString text, Task fn, QString hint = "") {
        auto title =
            fontMetrics().elidedText(text, Qt::ElideMiddle, panelWidth - 86 - (hint.isEmpty() ? 0 : 66));
        auto b = button(
            icon, text,
            [this, fn] {
                dismiss();
                fn();
            },
            "   " + title.replace("&", "&&"), "row");
        if (!hint.isEmpty()) {
            auto r = row();
            r->addStretch();
            r->addWidget(label(hint, "muted"));
            r->addSpacing(15);
            b->setLayout(r);
            b->findChild<QLabel *>()->setAttribute(Qt::WA_TransparentForMouseEvents);
        }
        body->addWidget(b);
    }
    void paragraph(QString text) {
        auto l = label(text);
        l->setWordWrap(true);
        l->setFixedWidth(panelWidth - 48);
        l->setMargin(10);
        l->setTextInteractionFlags(Qt::TextSelectableByMouse);
        body->addWidget(l);
    }
    void recent() {
        panel("Recent videos", 392);
        for (auto path : prefs.recent)
            option("clock", titleOf(path), [=] { openFiles({path}); });
        option(prefs.remember ? "check" : "clock", "Remember history and position", [this] {
            prefs.remember = !prefs.remember;
            if (!prefs.remember)
                clearHistory();
            else
                checkpoint();
        });
        option("close", "Clear history", [this] { clearHistory(); });
        place();
    }
    void clearHistory() {
        prefs.resume = {};
        prefs.recent.clear();
        prefs.save(volume->value());
        buildHome();
        notify("History cleared");
    }
    void more(QPoint at = {}) {
        panel("More", 306, false, at);
        option("file", "Open video…", [this] { browse(); }, "Ctrl+O");
        option("open", "Open folder…", [this] { browse(false, true); });
        option("clock", "Recent videos", [this] { recent(); }, "›");
        option("update", "Update SNS Player…", [this] { updatePlayer(); });
        if (!file.isEmpty()) {
            option(
                "list", side->isVisible() ? "Hide playlist" : "Show playlist", [this] { toggleList(); },
                "P");
            option("plus", "Add to playlist…", [this] { browse(true); }, "Ctrl+L");
            option("mini", mini ? "Exit mini player" : "Mini player", [this] { miniMode(); }, "Ctrl+M");
            option(
                "full", isFullScreen() ? "Exit fullscreen" : "Fullscreen", [this] { fullscreen(); },
                "F");
            option("camera", "Save frame…", [this] { snapshot(); }, "S");
            option("info", "Video details", [this] { details(); }, "I");
            option("open", "Show in folder", [this] { reveal(file); });
            option("stop", "Stop and go home", [this] { stop(); }, "X");
        }
        option("tune", "Keyboard shortcuts", [this] { help(); }, "F1");
        option("info", "About SNS Player", [this] {
            panel("SNS Player", 370, true);
            paragraph("Version " SNS_VERSION "\n\nC++ · Qt · libmpv\nGPL-3.0-or-later");
            place();
        });
        option("close", "Quit", [this] { close(); }, "Ctrl+Q");
        place();
    }
    void reveal(QString path) {
        QDesktopServices::openUrl(QUrl::fromLocalFile(QFileInfo(path).absolutePath()));
    }
    void speeds() {
        panel("Playback speed", 236);
        for (double v : {.25, .5, .75, 1., 1.25, 1.5, 1.75, 2., 2.5, 3.})
            option(v == rate ? "check" : "clock", QString::number(v) + "×", [=] { setRate(v); });
        place();
    }
    void addSub(QString path) {
        e.command({"sub-add", path, "select"});
        notify("Captions on");
    }
    void browseSub() {
        auto path = QFileDialog::getOpenFileName(this, "Load subtitles", QFileInfo(file).absolutePath(),
                                                 "Captions (*.srt *.vtt *.ass *.ssa)");
        if (!path.isEmpty())
            addSub(path);
    }
    void tracks(bool subs) {
        QString prop = subs ? "sid" : "aid";
        auto current = e.get(prop);
        for (int i = 0; i < e.num("track-list/count"); i++) {
            QString root = "track-list/" + QString::number(i) + "/";
            if (e.get(root + "type") != (subs ? "sub" : "audio"))
                continue;
            QString id = e.get(root + "id");
            QString title = (e.get(root + "lang") + " " + e.get(root + "title")).trimmed();
            if (title.isEmpty())
                title = titleOf(e.get(root + "external-filename"));
            if (title.isEmpty())
                title = "Track " + id + "  ·  " + e.get(root + "codec");
            option(current == id ? "check" : subs ? "cc" : "sound", title, [=] { e.set(prop, id); });
        }
    }
    void captions() {
        panel("Captions", 332);
        option(e.get("sid") == "no" ? "check" : "close", "Off", [this] { e.set("sid", "no"); });
        tracks(true);
        option("open", "Load subtitles…", [this] { browseSub(); }, "Ctrl+U");
        option("tune", "Subtitle size", [this] {
            panel("Subtitle size");
            for (double v : {.75, 1., 1.25, 1.5, 2.})
                option("cc", QString::number(v * 100) + "%", [=] { e.set("sub-scale", v); });
            place();
        });
        place();
    }
    void sizeMode(QString m) {
        mode = m;
        e.set("keepaspect", m == "Stretch" ? "no" : "yes");
        e.set("panscan", m == "Fill" ? 1 : 0);
        e.set("video-unscaled", m.startsWith("Actual") ? "yes" : "no");
        e.set("video-aspect-override", m.contains(':') && !m.startsWith("Actual") ? m : "-1");
    }
    void rotate() {
        angle = (angle + 90) % 360;
        e.set("video-rotate", angle);
        notify(QString::number(angle) + "°");
    }
    void settings() {
        panel("Settings", 320);
        option(
            "sound", "Audio track",
            [this] {
                panel("Audio track");
                tracks(false);
                place();
            },
            "›");
        option(
            "full", "Video size",
            [this] {
                panel("Video size");
                for (auto m : QStringList{"Fit", "Actual size (1:1)", "Fill", "Stretch", "16:9", "4:3"})
                    option(mode == m ? "check" : "full", m, [=] { sizeMode(m); });
                place();
            },
            "›");
        option("tune", "Picture and sync", [this] { adjust(); }, "›");
        option("update", "Rotate 90°", [this] { rotate(); }, "R");
        option("clock", "Jump to time…", [this] { goTime(); }, "Ctrl+G");
        option(
            "repeat",
            ab < 0     ? "Set loop start"
            : ab < 1e8 ? "Set loop end"
                       : "Clear loop",
            [this] { mark(); }, "B");
        option("info", "Video details", [this] { details(); }, "I");
        option("tune", e.get("hwdec") == "no" ? "Enable hardware decoding" : "Use software decoding",
               [this] {
                   e.set("hwdec", e.get("hwdec") == "no" ? "auto-safe" : "no");
                   notify("Decoder preference changed");
               });
        place();
    }
    void adjust() {
        panel("Picture and sync", 408, true);
        QList<QSlider *> sliders;
        for (auto prop :
             QStringList{"brightness", "contrast", "saturation", "audio-delay", "sub-delay"}) {
            bool delay = prop.contains("delay");
            auto r = row();
            auto name = prop;
            name.replace("-", " ");
            name[0] = name.at(0).toUpper();
            auto slider = new QSlider(Qt::Horizontal);
            slider->setRange(delay ? -5000 : -100, delay ? 5000 : 100);
            auto field = label("");
            field->setFixedWidth(82);
            field->setAlignment(Qt::AlignRight | Qt::AlignVCenter);
            auto show = [=](int value) {
                field->setText(QString::number(value) + (delay ? " ms" : ""));
            };
            slider->setValue(qRound(e.num(prop.toLatin1()) * (delay ? 1000 : 1)));
            show(slider->value());
            connect(slider, &QSlider::valueChanged, slider, [=](int value) {
                show(value);
                e.set(prop, delay ? value / 1000. : value);
            });
            r->addWidget(label(name));
            r->addStretch();
            r->addWidget(field);
            body->addLayout(r);
            body->addWidget(slider);
            sliders << slider;
        }
        auto reset = button(
            "update", "Reset adjustments",
            [=] {
                for (auto s : sliders)
                    s->setValue(0);
            },
            "  Reset", "soft");
        body->addWidget(reset);
        place();
    }
    void goTime() {
        panel("Jump to time", 330, true);
        auto field = new QLineEdit(clockText(position));
        body->addWidget(field);
        auto go = [=] {
            double pos = 0;
            bool ok = false;
            for (QString part : field->text().split(':')) {
                pos = pos * 60 + part.toDouble(&ok);
                if (!ok)
                    break;
            }
            if (ok && pos >= 0 && pos <= length) {
                dismiss();
                jump(pos);
            } else
                notify("Enter a time within this video");
        };
        connect(field, &QLineEdit::returnPressed, field, go);
        body->addWidget(button("clock", "Jump", go, " Jump", "soft"));
        place();
        field->setFocus();
        field->selectAll();
    }
    void snapshot() {
        QString save = QStandardPaths::writableLocation(QStandardPaths::PicturesLocation) + "/SNS-" +
                       QDateTime::currentDateTime().toString("yyyyMMdd-hhmmss") + ".png";
        auto path = QFileDialog::getSaveFileName(this, "Save frame", save, "PNG (*.png)");
        if (!path.isEmpty())
            e.command({"screenshot-to-file", path, "video"}, 2);
    }
    void details() {
        panel("Video details", 440, true);
        QString hw = e.get("hwdec-current");
        paragraph(titleOf(file) + "\n\n" + e.get("width") + " × " + e.get("height") + "   ·   " +
                  QString::number(e.num("container-fps"), 'g', 5) + " fps   ·   " +
                  e.get("video-format") + "\n" + clockText(length) + "   ·   " + QString::number(rate) +
                  "×   ·   " + mode + "\n\nRenderer     " + (e.gpu ? "OpenGL" : "Software") +
                  "\nDecoder       " + (hw.isEmpty() || hw == "no" ? "Software" : hw) +
                  "\nDropped frames     " + QString::number(int(e.num("frame-drop-count"))) +
                  "\nAudio     " +
                  (e.get("audio-codec-name").isEmpty()
                       ? QString("None")
                       : e.get("audio-codec-name") + "   ·   " + e.get("audio-params/channel-count") +
                             " channels") +
                  "\nTracks    " + e.get("track-list/count"));
        place();
    }
    void help() {
        panel("Keyboard shortcuts", 434, true);
        paragraph(
            "Ctrl+O     Open video        Ctrl+Shift+O     Folder\nCtrl+L     Add videos        P     "
            "Playlist\n\nSpace / K     Play or pause\n← / →     Seek 10 seconds\nShift + ← / →     "
            "Previous / next\n↑ / ↓     Volume        M     Mute\n[ / ]     Speed        Backspace     "
            "Normal speed\n, / .     Step frame        0–9     Seek by tenths\nCtrl+G     Jump        B "
            "    A–B loop\nV     Captions        Ctrl+U     Load subtitles\nF / F11     Fullscreen      "
            "  Esc     Back\nCtrl+M     Mini player        R     Rotate\nS     Save frame        I     "
            "Video details\nX     Home        Ctrl+Q     Quit");
        place();
    }
    void updatePlayer(QString local = {}) {
        panel("Update SNS Player", 398, true);
        auto msg = label("Checking for updates…");
        msg->setWordWrap(true);
        msg->setMargin(10);
        msg->setFixedWidth(356);
        body->addWidget(msg);
        place();
        auto job = new Updater(this);
        updater = job;
        job->message = [=](QString text) {
            if (updater == job) {
                msg->setText(text);
                place();
            }
        };
        job->fail = [=](QString reason) {
            if (updater != job)
                return;
            msg->setText(reason);
            option("update", "Check again", [this] { updatePlayer(); });
            option("open", "Open .deb…", [this] {
                auto filename = QFileDialog::getOpenFileName(this, "Choose an installer", {},
                                                             "Ubuntu package (*.deb)");
                if (filename.isEmpty())
                    return;
                panel("Install local package", 410, true);
                paragraph("Only install packages you trust.\n\n" + filename);
                option("update", "Install and restart", [=] { updatePlayer(filename); });
                place();
            });
            place();
        };
        job->done = [=] {
            checkpoint();
            QStringList args;
            if (!file.isEmpty())
                args << file;
            if (QProcess::startDetached("/usr/bin/sns-player", args))
                close();
            else
                job->fail("Installed. Please reopen SNS Player.");
        };
        if (local.isEmpty())
            job->start();
        else if (!job->local(local) && body->count() == 1)
            job->fail("Could not read installer.");
    }
    void fullscreen() {
        cancelGesture();
        if (file.isEmpty() || (updater && updater->installing()))
            return;
        if (sheet)
            dismiss();
        toast->hide();
        if (side->isVisible())
            toggleList();
        setFocus();
        lastPointer = QCursor::pos();
        if (mini)
            miniMode();
        if (isFullScreen()) {
            if (wasMax)
                showMaximized();
            else
                showNormal();
        } else {
            wasMax = isMaximized();
            showFullScreen();
        }
        arrange();
        showBar();
    }
    void miniMode() {
        if (isFullScreen())
            fullscreen();
        if (side->isVisible())
            toggleList();
        mini = !mini;
        if (mini) {
            restoreMax = isMaximized();
            showNormal();
            setMinimumSize(260, 150);
            bar->hide();
            subtitleMargin(false);
            resize(450, 254);
        } else {
            setMinimumSize(670, 396);
            resize(1080, 660);
            showBar();
        }
        setWindowFlag(Qt::WindowStaysOnTopHint, mini);
        if (!mini && restoreMax)
            showMaximized();
        else
            showNormal();
    }
    bool eventFilter(QObject *obj, QEvent *ev) override {
        auto w = qobject_cast<QWidget *>(obj);
        if (!w || w->window() != this)
            return false;
        if ((w == this && (ev->type() == QEvent::WindowDeactivate || ev->type() == QEvent::Hide)) ||
            (w == video && ev->type() == QEvent::UngrabMouse))
            cancelGesture();
        // Changes in overlay visibility generate synthetic hover events.
        // Only actual pointer movement should wake the hidden controls.
        if (ev->type() == QEvent::MouseMove) {
            auto global = static_cast<QMouseEvent *>(ev)->globalPos();
            if (global != lastPointer) {
                lastPointer = global;
                showBar();
            }
        } else if (ev->type() == QEvent::MouseButtonRelease) {
            if (static_cast<QMouseEvent *>(ev)->button() == Qt::LeftButton) {
                if (boosting) {
                    cancelGesture();
                } else if (hold.isActive()) {
                    hold.stop();
                    // Only a short release may toggle pause. Count the double-click
                    // interval from the original press, including time already held.
                    int delay = QApplication::doubleClickInterval() + 20 - int(pressAge.elapsed());
                    click.start(qMax(0, delay));
                }
            }
            showBar();
        }
        if (ev->type() == QEvent::MouseButtonPress && !isFullScreen() && !isMaximized() &&
            windowHandle()) {
            auto m = static_cast<QMouseEvent *>(ev);
            auto pt = mapFromGlobal(m->globalPos());
            Qt::Edges edges;
            if (pt.x() < 5)
                edges |= Qt::LeftEdge;
            if (pt.x() >= width() - 5)
                edges |= Qt::RightEdge;
            if (pt.y() < 5)
                edges |= Qt::TopEdge;
            if (pt.y() >= height() - 5)
                edges |= Qt::BottomEdge;
            if (edges && m->button() == Qt::LeftButton && windowHandle()->startSystemResize(edges))
                return true;
        }
        if (w == titleBar &&
            (ev->type() == QEvent::MouseButtonPress || ev->type() == QEvent::MouseButtonDblClick)) {
            if (static_cast<QMouseEvent *>(ev)->button() == Qt::LeftButton) {
                if (ev->type() == QEvent::MouseButtonDblClick)
                    toggleMaximized();
                else if (windowHandle())
                    windowHandle()->startSystemMove();
                return true;
            }
        }
        if (updater && updater->installing() && ev->type() == QEvent::MouseButtonPress)
            return true;
        if (ev->type() == QEvent::MouseButtonPress && sheet && w != sheet && !sheet->isAncestorOf(w)) {
            if (updater && updater->installing())
                return true;
            dismiss();
            if (w == video || w == home)
                return true;
        }
        if (w == video || (w == this && !file.isEmpty())) {
            if (ev->type() == QEvent::MouseButtonPress || ev->type() == QEvent::MouseButtonDblClick) {
                auto m = static_cast<QMouseEvent *>(ev);
                QPoint point = mapFromGlobal(m->globalPos());
                if (w == this && childAt(point) != video)
                    return false;
                if (m->button() == Qt::LeftButton) {
                    // Some backends deliver two presses instead of a double-click.
                    bool pair = click.isActive() && (m->globalPos() - firstPress).manhattanLength() <=
                                                        QApplication::startDragDistance();
                    if (ev->type() == QEvent::MouseButtonDblClick || pair)
                        fullscreen();
                    else {
                        firstPress = m->globalPos();
                        click.stop();
                        pressAge.restart();
                        hold.start(450);
                    }
                } else if (m->button() == Qt::RightButton) {
                    cancelGesture();
                    more(point);
                }
                return true;
            }
            if (ev->type() == QEvent::Wheel) {
                auto delta = static_cast<QWheelEvent *>(ev)->angleDelta().y();
                if (delta)
                    volume->setValue(volume->value() + (delta > 0 ? 5 : -5));
                showBar();
                return true;
            }
        }
        if (ev->type() == QEvent::KeyPress) {
            auto key = static_cast<QKeyEvent *>(ev);
            if (key->key() == Qt::Key_Escape && sheet) {
                dismiss();
                return true;
            }
            if (w == filter && key->key() == Qt::Key_Escape) {
                toggleList();
                return true;
            }
            if (sheet && updater && updater->installing())
                return true;
        }
        return false;
    }
    void keyPressEvent(QKeyEvent *k) override {
        int key = k->key();
        bool shift = k->modifiers() & Qt::ShiftModifier;
        if (key == Qt::Key_Escape) {
            if (sheet)
                dismiss();
            else if (side->isVisible())
                toggleList();
            else if (isFullScreen())
                fullscreen();
            else if (mini)
                miniMode();
            return;
        }
        if (sheet)
            return;
        if (k->modifiers() & Qt::ControlModifier) {
            if (key == Qt::Key_O)
                browse(false, shift);
            else if (key == Qt::Key_Q)
                close();
            else if (key == Qt::Key_L)
                browse(true);
            else if (!file.isEmpty()) {
                if (key == Qt::Key_M)
                    miniMode();
                if (key == Qt::Key_U)
                    browseSub();
                if (key == Qt::Key_G)
                    goTime();
            }
            return;
        }
        if (key == Qt::Key_F1) {
            help();
            return;
        }
        if (file.isEmpty())
            return;
        switch (key) {
        case Qt::Key_Space:
        case Qt::Key_K:
            toggle();
            break;
        case Qt::Key_F:
        case Qt::Key_F11:
            fullscreen();
            break;
        case Qt::Key_P:
            if (mini)
                miniMode();
            toggleList();
            break;
        case Qt::Key_X:
            stop();
            break;
        case Qt::Key_S:
            snapshot();
            break;
        case Qt::Key_R:
            rotate();
            break;
        case Qt::Key_I:
            details();
            break;
        case Qt::Key_V:
            captions();
            break;
        case Qt::Key_B:
            mark();
            break;
        case Qt::Key_M:
            mute();
            break;
        case Qt::Key_Home:
            jump(0);
            break;
        case Qt::Key_Comma:
            e.command({"frame-back-step"});
            break;
        case Qt::Key_Period:
            e.command({"frame-step"});
            break;
        case Qt::Key_BracketLeft:
            setRate(rate - .25);
            break;
        case Qt::Key_BracketRight:
            setRate(rate + .25);
            break;
        case Qt::Key_Backspace:
            setRate(1);
            break;
        case Qt::Key_Up:
        case Qt::Key_Down:
            volume->setValue(volume->value() + (key == Qt::Key_Up ? 5 : -5));
            break;
        case Qt::Key_Left:
        case Qt::Key_Right: {
            int dir = key == Qt::Key_Right ? 1 : -1;
            if (shift)
                step(dir);
            else
                skip(dir * 10);
            break;
        }
        default:
            if (key >= Qt::Key_0 && key <= Qt::Key_9)
                jump(length * (key - Qt::Key_0) / 10.);
            else
                return;
        }
        showBar();
    }
    void dragEnterEvent(QDragEnterEvent *ev) override {
        if (ev->mimeData()->hasUrls())
            ev->acceptProposedAction();
    }
    void dropEvent(QDropEvent *ev) override {
        QStringList paths;
        for (auto url : ev->mimeData()->urls())
            if (url.isLocalFile())
                paths << url.toLocalFile();
        if (!paths.isEmpty()) {
            dismiss();
            openFiles(paths);
            ev->acceptProposedAction();
        }
    }
    void closeEvent(QCloseEvent *ev) override {
        if (updater && updater->installing()) {
            ev->ignore();
            return;
        }
        checkpoint();
        ev->accept();
    }
};
#ifndef SNS_TEST
int main(int argc, char **argv) {
    if (argc == 2 && QByteArray(argv[1]) == "--version") {
        puts("SNS Player " SNS_VERSION);
        return 0;
    }
    QApplication::setAttribute(Qt::AA_ShareOpenGLContexts);
    QApplication::setAttribute(Qt::AA_EnableHighDpiScaling);
    QApplication app(argc, argv);
    setlocale(LC_NUMERIC, "C");
    app.setApplicationName("SNS Player");
    app.setDesktopFileName("sns-player");
    app.setStyle("Fusion");
    app.setStyleSheet(theme);
    app.setWindowIcon(QIcon("/usr/share/icons/hicolor/scalable/apps/sns-player.svg"));
    Player window;
    auto paths = app.arguments().mid(1);
    if (paths.isEmpty())
        window.show();
    else
        window.showMaximized();
    QTimer::singleShot(0, &window, [&] { window.start(paths); });
    return app.exec();
}
#endif
