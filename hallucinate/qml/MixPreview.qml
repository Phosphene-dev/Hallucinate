import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "."

// A daily mix's songs, to look through before playing it, or to play from one of them on (Discover and Home).
// Also a ListenBrainz playlist's (source: lbPlaylists), with its songs that aren't in the library listed below.
Dialog {
    id: mixPreview
    objectName: "mixPreview"
    function show(i, from) {
        source = from || discover
        index = i
        mix = source.mixes[i] || ({})
        songs = source.mixSongs(i)
        missing = source.missingSongs ? source.missingSongs(i) : []
        open()
    }
    property var source: discover
    property var missing: []
    readonly property bool canWish: typeof onlineDiscover !== "undefined" && shell.features.discoverWishlist !== false
    parent: Overlay.overlay
    anchors.centerIn: parent
    modal: true
    padding: 18
    property int index: -1
    property var mix: ({})
    property var songs: []
    width: Math.min(620, (parent ? parent.width : 800) - 60)
    height: Math.min(640, (parent ? parent.height : 700) - 60)
    title: mix.title || ""
    contentItem: ColumnLayout {
        spacing: 12
        Text {
            textFormat: Text.PlainText
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
            text: (mixPreview.mix.subtitle ? mixPreview.mix.subtitle + "  ·  " : "")
                  + (mixPreview.mix.note ? mixPreview.mix.note
                     : qsTr("%1 songs  ·  %2 min").arg(mixPreview.songs.length).arg(mixPreview.mix.minutes || 0))
            color: Theme.textDim; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(13)
        }
        Flow {
            Layout.fillWidth: true
            visible: mixPreview.songs.length > 0
            spacing: 8
            PillButton {
                objectName: "mixPreviewPlay"
                text: qsTr("Play"); primary: true
                onClicked: { mixPreview.source.playMix(mixPreview.index, false); mixPreview.close() }
            }
            PillButton {
                text: qsTr("Shuffle")
                onClicked: { mixPreview.source.playMix(mixPreview.index, true); mixPreview.close() }
            }
            PillButton {
                text: qsTr("Add to queue")
                onClicked: {
                    mixPreview.source.queueMix(mixPreview.index)
                    Nav.notify(qsTr("“%1” added to the queue").arg(mixPreview.mix.title))
                }
            }
            PillButton {
                text: qsTr("Save as a playlist")
                onClicked: {
                    var id = mixPreview.source.saveMix(mixPreview.index)
                    if (id >= 0) Nav.notifyAction(qsTr("Saved as a playlist: it stays as it is when the mix changes"),
                                                  qsTr("Open"), function () { mixPreview.close(); Nav.openPlaylist(id) })
                }
            }
        }
        ListView {
            id: mixSongList
            objectName: "mixPreviewSongs"
            visible: mixPreview.songs.length > 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            model: mixPreview.songs
            delegate: TrackRow {
                required property var modelData
                required property int index
                width: mixSongList.width - 12
                selectionSource: mixPreview.songs
                rowIndex: index
                number: index + 1
                path: modelData.path || ""
                title: modelData.title || ""
                artist: modelData.artist || ""
                album: modelData.album || ""
                durText: modelData.durText || ""
                artUrl: modelData.artUrl || ""
                audioFormat: modelData.codec || ""
                audioBitrate: modelData.bitrate || 0
                bitDepth: modelData.bit_depth || 0
                sampleRate: modelData.sample_rate || 0
                explicitTag: modelData.explicit || 0
                onActivated: { mixPreview.source.playMixFrom(mixPreview.index, index); mixPreview.close() }
                onEnqueue: player.enqueue(modelData)
            }
        }
            // a ListenBrainz playlist's songs that aren't here, to look into (and wish for)
        Text {
            textFormat: Text.PlainText
            objectName: "mixPreviewMissingTitle"
            visible: mixPreview.missing.length > 0
            Layout.fillWidth: true
            text: qsTr("Not in your library (%1)").arg(mixPreview.missing.length)
            color: Theme.text; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(14); font.weight: Font.DemiBold
        }
        ListView {
            id: missingList
            objectName: "mixPreviewMissing"
            visible: mixPreview.missing.length > 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            model: mixPreview.missing
            delegate: Item {
                required property var modelData
                width: missingList.width - 12
                height: 36
                Text {
                    textFormat: Text.PlainText
                    anchors { left: parent.left; right: wishButton.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                    elide: Text.ElideRight
                    text: modelData.artist + "  —  " + modelData.title + (modelData.album ? "  ·  " + modelData.album : "")
                    color: Theme.textDim; font.family: Theme.fontFamily; font.pixelSize: Theme.fontSize(13)
                }
                IconButton {
                    id: wishButton
                    anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                    visible: mixPreview.canWish
                    icon: "heart"
                    tip: modelData.album ? qsTr("Add its album to your wishlist") : qsTr("Add the artist to your wishlist")
                    onClicked: {
                        if (modelData.album) onlineDiscover.addWish("album", modelData.artist, modelData.album, "", "")
                        else onlineDiscover.addWish("artist", modelData.artist, "", "", "")
                        Nav.notify(qsTr("Added to your wishlist"))
                    }
                }
            }
        }
        PillButton {
            visible: !!mixPreview.mix.url
            text: qsTr("Open on ListenBrainz")
            onClicked: Qt.openUrlExternally(mixPreview.mix.url)
        }
    }
}
