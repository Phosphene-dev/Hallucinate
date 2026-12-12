import QtQuick
import QtQuick.Controls
import "."

// Add the song to a playlist, stop after this song, playback speed and sleep timer.
Menu {
    id: playback  // not "menu": the playlist items' own `menu` (their submenu) would hide it
    readonly property bool song: player.hasTrack && !(player.current.kind || "").length && (player.current.path || "").length > 0
    Menu {
        id: plSub
        objectName: "nowPlayingPlaylistMenu"
        title: qsTr("Add to playlist")
        icon.name: "playlist"
        // which playlists already hold these songs: ticked, and a click takes them out (issue 101)
        property var held: ({})
        property var heldPaths: []
        onAboutToShow: {
            heldPaths = [player.current.path]
            held = userLib.playlistCounts(heldPaths)
            for (var i = 0; i < count; i++) { var it = itemAt(i); if (it && it.have !== undefined) it.checked = it.full }
        }
        enabled: playback.song
        MenuItem { text: qsTr("New playlist…"); icon.name: "plus"; onTriggered: Nav.newPlaylistWith([player.current.path]) }
        MenuSeparator {}
        Instantiator {
            model: userLib.playlists
            delegate: MenuItem {
                required property int id
                required property string name
                readonly property int have: plSub.held[String(id)] || 0
                readonly property bool full: have > 0 && have >= plSub.heldPaths.length
                checkable: true
                text: Theme.plain(name) + (have > 0 && !full ? "  " + qsTr("(%1 of %2)").arg(Theme.num(have)).arg(Theme.num(plSub.heldPaths.length)) : "")
                onTriggered: full ? Nav.removeFromPlaylistId(id, name, [player.current.path], "“" + (player.current.title || qsTr("This song")) + "”")
                                  : Nav.addToPlaylist(id, name, [player.current.path], "“" + (player.current.title || qsTr("This song")) + "”")
            }
            onObjectAdded: (i, o) => plSub.addItem(o)
            onObjectRemoved: (i, o) => plSub.removeItem(o)
        }
    }
    MenuItem {
        objectName: "nowPlayingSpectrum"
        text: qsTr("Spectrum analyzer…")
        icon.name: "wave"
        enabled: playback.song && !/^(subsonic|jellyfin):\/\//.test(player.current.path || "")
        onTriggered: Nav.openSpectrum(player.current.path)
    }
    MenuSeparator {}
    Instantiator {  // Play on another device (also the cast button, where the bar has room for it)
        model: shell.features.casting !== false ? 1 : 0
        delegate: CastMenu {
            title: casting.active ? qsTr("Play on (%1)").arg(Theme.plain(casting.deviceName)) : qsTr("Play on")
            icon.name: "cast"
        }
        onObjectAdded: (i, o) => playback.insertMenu(3, o)
        onObjectRemoved: (i, o) => playback.removeMenu(o)
    }
    MenuItem {  // (also the sleep timer's "End of current track", and E)
        objectName: "stopAfterSong"
        text: qsTr("Stop after this song")
        icon.name: "pause"
        checkable: true
        checked: player.sleepAfterTrack
        enabled: player.hasTrack
        onTriggered: player.setSleepAfterTrack(checked)
    }
    Menu {
        id: speedMenu
        icon.name: "wave"
        readonly property bool episode: player.hasTrack && player.current.kind === "episode"
        // podcasts keep a speed of their own, and go up to 3×
        title: (episode ? qsTr("Podcast speed") : qsTr("Playback speed")) + (player.speed !== 1 ? " (" + Theme.speed(player.speed) + ")" : "")
        Repeater {
            model: speedMenu.episode ? [0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3] : [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2]
            MenuItem {
                required property real modelData
                text: Theme.speed(modelData)
                checkable: true
                checked: Math.abs(player.speed - modelData) < 0.001
                onTriggered: player.setSpeed(modelData)
            }
        }
    }
    MenuItem {
        objectName: "loopItem"
        // A, then B, then off; Shortcut B (main.qml)
        enabled: player.canLoop || player.loopA >= 0
        icon.name: "repeat"
        text: player.loopB >= 0 ? qsTr("Stop looping %1–%2").arg(Theme.fmtTime(player.loopA)).arg(Theme.fmtTime(player.loopB))
            : player.loopA >= 0 ? qsTr("Loop: mark the end here (B)")
            : qsTr("Loop a part: mark the start here (A)")
        onTriggered: Nav.markLoop()
    }
    Menu {
        icon.name: "history"
        title: player.sleepRemaining >= 0 ? qsTr("Sleep timer (%1 min)").arg(Theme.num(Math.ceil(player.sleepRemaining / 60)))
     : player.sleepAfterTrack ? qsTr("Sleep timer (end of track)") : player.sleepAfterAlbum ? qsTr("Sleep timer (end of album)") : qsTr("Sleep timer")
        MenuItem { text: qsTr("Off"); onTriggered: player.setSleepMinutes(0) }
        MenuItem {
            objectName: "sleepMore"
            visible: player.sleepRemaining >= 0  // a timer is running: give it longer without starting over
            height: visible ? implicitHeight : 0
            text: qsTr("+15 minutes")
            onTriggered: player.addSleepMinutes(15)
        }
        Repeater {
            model: [5, 10, 15, 30, 45, 60, 90]
            MenuItem {
                required property int modelData
                text: Theme.counted(qsTr("%n minute(s)", "", modelData), modelData)
                onTriggered: player.setSleepMinutes(modelData)
            }
        }
        MenuItem { text: qsTr("End of current track"); onTriggered: player.setSleepAfterTrack(true) }
        MenuItem {
            objectName: "sleepAfterAlbum"
            visible: player.hasTrack && !!player.current.album_key
            height: visible ? implicitHeight : 0
            text: qsTr("End of this album")
            onTriggered: player.setSleepAfterAlbum(true)
        }
    }
}
