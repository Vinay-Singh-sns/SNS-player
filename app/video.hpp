#pragma once
#include <QOpenGLExtraFunctions>
#include <QOpenGLFramebufferObject>
#include <QtConcurrent>
#include <QtWidgets>
#include <atomic>
#include <memory>
#include <mpv/client.h>
#include <mpv/render_gl.h>

// Only libmpv owns the playback clock. Coalesce wakeups without queuing copies
// of the decoded frames on the GUI thread.
struct Engine : QObject {
    mpv_handle *mp = mpv_create();
    mpv_render_context *ctx = nullptr;
    std::atomic_bool pending{false}, notified{false};
    std::function<void()> repaint, events;
    std::function<QList<QRect>()> regions;
    int frames = 0;
    bool gpu = false;
    Engine() {
        if (!mp)
            qFatal("Cannot create libmpv");
        auto opt = [this](const char *k, const char *v) {
            if (mpv_set_option_string(mp, k, v) < 0)
                qWarning() << "Unsupported option" << k;
        };
        opt("config", "no");
        opt("load-scripts", "no");
        opt("ytdl", "no");
        opt("osc", "no");
        opt("input-default-bindings", "no");
        opt("input-vo-keyboard", "no");
        opt("vo", "libmpv");
        opt("idle", "yes");
        opt("keep-open", "yes");
        opt("hwdec", "auto-safe");
        opt("osd-level", "0");
        opt("sub-auto", "fuzzy");
        opt("sub-margin-y", "32");
        opt("sid", "no");
        opt("screenshot-format", "png");
        opt("audio-display", "no");
        opt("access-references", "no");
        if (qEnvironmentVariableIsSet("SNS_SILENT"))
            opt("ao", "null");
        if (mpv_initialize(mp) < 0)
            qFatal("Cannot initialize libmpv");
        mpv_set_wakeup_callback(
            mp,
            [](void *p) {
                auto e = static_cast<Engine *>(p);
                if (!e->notified.exchange(true))
                    QMetaObject::invokeMethod(
                        e,
                        [e] {
                            e->notified = false;
                            if (e->events)
                                e->events();
                        },
                        Qt::QueuedConnection);
            },
            this);
    }
    void release() {
        if (ctx) {
            mpv_render_context_set_update_callback(ctx, nullptr, nullptr);
            mpv_render_context_free(ctx);
            ctx = nullptr;
        }
    }
    ~Engine() {
        mpv_set_wakeup_callback(mp, nullptr, nullptr);
        release();
        mpv_terminate_destroy(mp);
    }
    bool init(bool gl, std::function<void()> draw) {
        gpu = gl;
        mpv_opengl_init_params initGL{[](void *, const char *name) -> void * {
                                          return reinterpret_cast<void *>(
                                              QOpenGLContext::currentContext()->getProcAddress(name));
                                      },
                                      nullptr};
        mpv_render_param params[] = {
            {MPV_RENDER_PARAM_API_TYPE,
             const_cast<char *>(gl ? MPV_RENDER_API_TYPE_OPENGL : MPV_RENDER_API_TYPE_SW)},
            {gl ? MPV_RENDER_PARAM_OPENGL_INIT_PARAMS : MPV_RENDER_PARAM_INVALID, &initGL},
            {}};
        if (mpv_render_context_create(&ctx, mp, params) < 0)
            return false;
        repaint = std::move(draw);
        mpv_render_context_set_update_callback(
            ctx,
            [](void *p) {
                auto e = static_cast<Engine *>(p);
                if (!e->pending.exchange(true))
                    QMetaObject::invokeMethod(
                        e,
                        [e] {
                            e->pending = false;
                            if (e->ctx)
                                e->repaint();
                        },
                        Qt::QueuedConnection);
            },
            this);
        return true;
    }
    void command(QStringList args, quint64 id = 0) {
        QVector<QByteArray> bytes;
        QVector<const char *> raw;
        for (auto &a : args)
            bytes.append(a.toUtf8());
        for (auto &a : bytes)
            raw.append(a.constData());
        raw.append(nullptr);
        mpv_command_async(mp, id, raw.data());
    }
    void set(QString name, QString value) { command({"set", name, value}); }
    void set(QString name, double value) { set(name, QString::number(value, 'g', 12)); }
    QString get(QString name) const {
        auto p = mpv_get_property_string(mp, name.toUtf8());
        QString result = QString::fromUtf8(p ? p : "");
        mpv_free(p);
        return result;
    }
    double num(const char *name) const {
        double result = 0;
        mpv_get_property(mp, name, MPV_FORMAT_DOUBLE, &result);
        return result;
    }
    bool flag(const char *name) const {
        int result = 0;
        mpv_get_property(mp, name, MPV_FORMAT_FLAG, &result);
        return result;
    }
};

// Emulated GL can be much slower than libmpv's native software scaler.
// Probe once with a surface matching the desktop driver. CI can explicitly
// request Mesa GL to exercise the same framebuffer code as a physical GPU.
inline bool useOpenGL() {
    if (QGuiApplication::platformName() == "offscreen" || qEnvironmentVariableIsSet("SNS_SOFTWARE"))
        return false;
    QOpenGLContext probe;
    if (!probe.create() || probe.format().majorVersion() < 3)
        return false;
    QOffscreenSurface surface;
    surface.setFormat(probe.format());
    surface.create();
    if (!surface.isValid() || !probe.makeCurrent(&surface))
        return false;
    auto id = probe.functions()->glGetString(GL_RENDERER);
    QByteArray renderer = QByteArray(reinterpret_cast<const char *>(id)).toLower();
    probe.doneCurrent();
    if (qEnvironmentVariableIsSet("SNS_REQUIRE_GL"))
        return true;
    for (auto token : {"llvmpipe", "softpipe", "swrast", "swiftshader", "software rasterizer"})
        if (renderer.contains(token))
            return false;
    return !renderer.isEmpty();
}

class GLVideo final : public QOpenGLWidget {
    Engine &e;
    std::unique_ptr<QOpenGLFramebufferObject> small, tiny;
    void cleanup() {
        makeCurrent();
        small.reset();
        tiny.reset();
        e.release();
        doneCurrent();
    }

  public:
    explicit GLVideo(Engine &engine, QWidget *parent) : QOpenGLWidget(parent), e(engine) {
        setUpdateBehavior(NoPartialUpdate);
        connect(this, &QOpenGLWidget::frameSwapped, this, [this] {
            if (e.ctx && QOpenGLContext::currentContext() == context())
                mpv_render_context_report_swap(e.ctx);
        });
    }
    ~GLVideo() override {
        if (context())
            disconnect(context(), nullptr, this, nullptr);
        cleanup();
    }
    void initializeGL() override {
        connect(
            context(), &QOpenGLContext::aboutToBeDestroyed, this, [this] { cleanup(); },
            Qt::DirectConnection);
        e.init(true, [this] { update(); });
    }
    void paintGL() override {
        if (!e.ctx)
            return;
        double d = devicePixelRatioF();
        QSize sz = size() * d;
        mpv_opengl_fbo target{int(defaultFramebufferObject()), sz.width(), sz.height(), 0};
        int flip = 1, wait = 0;
        mpv_render_param params[] = {{MPV_RENDER_PARAM_OPENGL_FBO, &target},
                                     {MPV_RENDER_PARAM_FLIP_Y, &flip},
                                     {MPV_RENDER_PARAM_BLOCK_FOR_TARGET_TIME, &wait},
                                     {}};
        mpv_render_context_update(e.ctx);
        mpv_render_context_render(e.ctx, params);
        ++e.frames;
        // Only the strips under visible sheets pass through the two small
        // filter buffers. No glReadPixels, CPU frame conversion or screenshots.
        auto areas = e.regions();
        if (areas.isEmpty())
            return;
        auto f = context()->extraFunctions();
        if (!small || small->size() != sz / 4) {
            small.reset(new QOpenGLFramebufferObject(sz / 4));
            tiny.reset(new QOpenGLFramebufferObject(sz / 16));
        }
        if (!small->isValid() || !tiny->isValid()) {
            f->glBindFramebuffer(GL_FRAMEBUFFER, target.fbo);
            return;
        }
        auto blit = [f](GLuint a, QRect s, GLuint b, QRect t) {
            f->glBindFramebuffer(GL_READ_FRAMEBUFFER, a);
            f->glBindFramebuffer(GL_DRAW_FRAMEBUFFER, b);
            f->glBlitFramebuffer(s.x(), s.y(), s.right() + 1, s.bottom() + 1, t.x(), t.y(),
                                 t.right() + 1, t.bottom() + 1, GL_COLOR_BUFFER_BIT, GL_LINEAR);
        };
        for (auto area : areas) {
            QRect r = area.intersected(rect());
            if (r.isEmpty())
                continue;
            QRect src(qRound(r.x() * d), sz.height() - qRound((r.bottom() + 1) * d),
                      qRound(r.width() * d), qRound(r.height() * d));
            QRect s(QPoint(), src.size() / 4), t(QPoint(), src.size() / 16);
            if (t.isEmpty())
                continue;
            blit(target.fbo, src, small->handle(), s);
            blit(small->handle(), s, tiny->handle(), t);
            blit(tiny->handle(), t, target.fbo, src);
        }
        f->glBindFramebuffer(GL_FRAMEBUFFER, target.fbo);
    }
};

// Used on desktops without a usable OpenGL context and for headless tests.
class RasterVideo final : public QWidget {
    Engine &e;
    QImage frame;
    bool dirty = true;

  public:
    RasterVideo(Engine &engine, QWidget *parent) : QWidget(parent), e(engine) {
        setAttribute(Qt::WA_OpaquePaintEvent);
        e.set("hwdec", "no");
        if (!e.init(false, [this] {
                dirty = true;
                update();
            }))
            qFatal("Cannot initialize software rendering");
    }
    ~RasterVideo() override { e.release(); }
    void paintEvent(QPaintEvent *) override {
        auto d = devicePixelRatioF();
        auto sz = size() * d;
        if (frame.size() != sz) {
            frame = QImage(sz, QImage::Format_RGB32);
            dirty = true;
        }
        if (frame.isNull())
            return;
        if (dirty) {
            dirty = false;
            int wh[] = {sz.width(), sz.height()}, wait = 0;
            size_t stride = frame.bytesPerLine();
            char fmt[] = "bgr0";
            mpv_render_param params[] = {{MPV_RENDER_PARAM_SW_SIZE, wh},
                                         {MPV_RENDER_PARAM_SW_FORMAT, fmt},
                                         {MPV_RENDER_PARAM_SW_STRIDE, &stride},
                                         {MPV_RENDER_PARAM_SW_POINTER, frame.bits()},
                                         {MPV_RENDER_PARAM_BLOCK_FOR_TARGET_TIME, &wait},
                                         {}};
            mpv_render_context_update(e.ctx);
            mpv_render_context_render(e.ctx, params);
            ++e.frames;
        }
        QPainter p(this);
        p.drawImage(rect(), frame);
        p.setRenderHint(QPainter::SmoothPixmapTransform);
        for (auto r : e.regions()) {
            r = r.intersected(rect());
            if (r.isEmpty())
                continue;
            QImage patch(r.size() / 14, QImage::Format_RGB32);
            QPainter reduce(&patch);
            reduce.setRenderHint(QPainter::SmoothPixmapTransform);
            reduce.drawImage(patch.rect(), frame, QRect(r.topLeft() * d, r.size() * d));
            reduce.end();
            QPainterPath shape;
            shape.addRoundedRect(r, 18, 18);
            p.setClipPath(shape);
            p.drawImage(r, patch);
        }
    }
};
