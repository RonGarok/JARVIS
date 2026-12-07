import QtQuick
import QtQuick.Controls
import QtQuick.Window
import QtQuick.Layouts

ApplicationWindow {
    id: root
    width: 760
    height: 650
    minimumWidth: 560
    minimumHeight: 520
    visible: true
    title: "J.A.R.V.I.S."
    color: "#050b14"

    property color cyan: "#53dfff"
    property color muted: "#7193a8"
    property bool startupComplete: false

    Timer {
        interval: 1900
        running: true
        onTriggered: root.startupComplete = true
    }

    Rectangle {
        anchors.fill: parent
        color: "transparent"
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#071522" }
            GradientStop { position: 0.55; color: "#050b14" }
            GradientStop { position: 1.0; color: "#02060c" }
        }
    }

    Canvas {
        anchors.fill: parent
        opacity: 0.16
        onPaint: {
            const ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            ctx.strokeStyle = "#1c5872"
            ctx.lineWidth = 1
            for (let x = 0; x < width; x += 32) {
                ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, height); ctx.stroke()
            }
            for (let y = 0; y < height; y += 32) {
                ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(width, y); ctx.stroke()
            }
        }
    }

    Column {
        anchors.fill: parent
        anchors.margins: 28
        spacing: 12

        Row {
            width: parent.width
            spacing: 10
            Column {
                spacing: 2
                Text {
                    text: "J.A.R.V.I.S."
                    color: root.cyan
                    font.pixelSize: 24
                    font.bold: true
                    font.letterSpacing: 4
                }
                Text {
                    text: "PERSONAL INTELLIGENCE SYSTEM  /  v0.2"
                    color: root.muted
                    font.pixelSize: 9
                    font.letterSpacing: 2
                }
            }
            Item { width: 1; height: 1 }
            Rectangle {
                width: 10; height: 10; radius: 5
                color: controller.state === "error" ? "#ff596b" : "#53dfff"
                anchors.verticalCenter: parent.verticalCenter
            }
        }

        Item { width: 1; height: 14 }

        Item {
            width: parent.width
            height: 300

            Item {
                id: core
                width: 260
                height: 260
                anchors.centerIn: parent

                Repeater {
                    model: 4
                    delegate: Rectangle {
                        width: 180 + index * 24
                        height: width
                        radius: width / 2
                        anchors.centerIn: parent
                        color: "transparent"
                        border.width: index === 0 ? 2 : 1
                        border.color: index % 2 === 0 ? "#4ddfff" : "#287c9e"
                        opacity: 0.75 - index * 0.12
                        RotationAnimation on rotation {
                            from: 0
                            to: index % 2 === 0 ? 360 : -360
                            duration: 14000 + index * 5000
                            loops: Animation.Infinite
                        }
                    }
                }

                Rectangle {
                    width: 118; height: 118; radius: 59
                    anchors.centerIn: parent
                    color: "#0a2638"
                    border.color: root.cyan
                    border.width: 2
                    opacity: 0.95
                    SequentialAnimation on scale {
                        loops: Animation.Infinite
                        NumberAnimation { to: 1.06; duration: 1200; easing.type: Easing.InOutSine }
                        NumberAnimation { to: 0.96; duration: 1200; easing.type: Easing.InOutSine }
                    }
                    Text {
                        anchors.centerIn: parent
                        text: "J"
                        color: root.cyan
                        font.pixelSize: 62
                        font.family: "Segoe UI Light"
                    }
                }

                Rectangle {
                    width: 270; height: 270; radius: 135
                    anchors.centerIn: parent
                    color: "transparent"
                    border.color: "#265d78"
                    border.width: 1
                    opacity: 0.45
                }
            }
        }

        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: controller.state === "listening" ? "LISTENING" :
                  controller.state === "processing" ? "PROCESSING" :
                  controller.state === "speaking" ? "SPEAKING" :
                  controller.state === "error" ? "SYSTEM NOTICE" :
                  controller.state === "starting" ? "INITIALIZING" : "STANDBY"
            color: root.cyan
            font.pixelSize: 13
            font.letterSpacing: 4
        }

        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            text: controller.status
            color: "#b5d5e4"
            font.pixelSize: 12
        }

        Rectangle {
            width: parent.width
            height: 1
            color: "#1d4559"
            opacity: 0.8
        }

        Column {
            width: parent.width
            spacing: 7
            Text { text: "DERNIÈRE COMMANDE"; color: root.muted; font.pixelSize: 9; font.letterSpacing: 2 }
            Text {
                width: parent.width
                text: controller.transcript.length ? "›  " + controller.transcript : "›  En attente d'une commande vocale"
                color: "#d7edf7"
                wrapMode: Text.Wrap
                font.pixelSize: 13
            }
            Text { text: "RÉPONSE"; color: root.muted; font.pixelSize: 9; font.letterSpacing: 2 }
            Text {
                width: parent.width
                text: controller.response
                color: "#8bb6ca"
                wrapMode: Text.Wrap
                font.pixelSize: 12
            }
        }

        Item { Layout.fillHeight: true }

        Row {
            width: parent.width
            spacing: 12
            Text {
                text: "WAKE WORD LOCAL  /  " + (controller.listening ? "CAPTURE" : (controller.microphoneEnabled ? "ACTIF" : "COUPÉ"))
                color: controller.microphoneEnabled ? root.cyan : "#ff8792"
                font.pixelSize: 9
                font.letterSpacing: 1
                anchors.verticalCenter: parent.verticalCenter
            }
            Item { width: 1; height: 1 }
            Button {
                text: controller.microphoneEnabled ? "COUPER MICRO" : "ACTIVER MICRO"
                onClicked: controller.toggleMicrophone()
                padding: 8
                contentItem: Text {
                    text: parent.text
                    color: root.cyan
                    font.pixelSize: 9
                    font.letterSpacing: 1
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
                background: Rectangle {
                    color: "#0b2433"
                    border.color: "#287c9e"
                    border.width: 1
                    radius: 3
                }
            }
            Text {
                text: "AUDIO LOCAL · CLOUD APRÈS ACTIVATION"
                color: root.muted
                font.pixelSize: 9
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }

    Rectangle {
        id: startupOverlay
        anchors.fill: parent
        z: 20
        color: "#020811"
        opacity: root.startupComplete ? 0 : 1
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 650 } }

        Column {
            anchors.centerIn: parent
            spacing: 18
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "J"
                color: root.cyan
                font.pixelSize: 92
                font.family: "Segoe UI Light"
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "J.A.R.V.I.S."
                color: root.cyan
                font.pixelSize: 22
                font.letterSpacing: 7
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: "INITIALIZING SYSTEMS"
                color: root.muted
                font.pixelSize: 9
                font.letterSpacing: 3
            }
            Rectangle {
                width: 180; height: 2
                color: "#163c51"
                anchors.horizontalCenter: parent.horizontalCenter
                Rectangle {
                    width: parent.width * 0.72
                    height: parent.height
                    color: root.cyan
                    SequentialAnimation on x {
                        loops: Animation.Infinite
                        NumberAnimation { from: 0; to: 50; duration: 700 }
                        NumberAnimation { from: 50; to: 0; duration: 700 }
                    }
                }
            }
        }
    }

    Shortcut {
        sequence: "Escape"
        onActivated: Qt.quit()
    }

    onClosing: controller.stop()
}
