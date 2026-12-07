import QtQuick
import QtQuick.Controls
import QtQuick.Window

ApplicationWindow {
    id: root
    width: 620
    height: 360
    visible: true
    title: "J.A.R.V.I.S. — démarrage"
    color: startupComplete ? "transparent" : "#02060c"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool

    property bool startupComplete: false
    property int bootIndex: 0
    property var bootMessages: [
        "[BOOT] Initialisation de J.A.R.V.I.S.",
        "[OK] Chargement du noyau applicatif Python / Qt",
        "[OK] Interface holographique minimale préparée",
        "[OK] Détecteur local « Hey JARVIS » chargé",
        "[OK] Pipeline audio 16 kHz initialisé",
        "[NET] Configuration OpenRouter : Fish Audio / ERNIE",
        "[OK] Synthèse vocale française : Henri",
        "[SYS] Vérification du microphone et des services…",
        "[READY] Passage en mode assistant discret"
    ]

    property color stateColor:
        controller.state === "listening" ? "#5cecff" :
        controller.state === "processing" || controller.state === "thinking" ? "#ffc766" :
        controller.state === "speaking" ? "#78f0b0" :
        controller.state === "error" ? "#ff596b" :
        controller.microphoneEnabled ? "#4ca9ce" : "#65717c"

    function finishBoot() {
        startupComplete = true
        title = "J.A.R.V.I.S."
        width = 104
        height = 104
        x = Screen.width - width - 28
        y = Screen.height - height - 90
    }

    Timer {
        interval: 390
        repeat: true
        running: !root.startupComplete
        onTriggered: {
            if (root.bootIndex < root.bootMessages.length) {
                root.bootIndex += 1
            } else {
                stop()
                root.finishBoot()
            }
        }
    }

    Rectangle {
        anchors.fill: parent
        visible: !root.startupComplete
        color: "#02060c"
        border.color: "#17445a"
        border.width: 1

        Column {
            anchors.fill: parent
            anchors.margins: 24
            spacing: 10

            Row {
                spacing: 8
                Text {
                    text: "J.A.R.V.I.S."
                    color: "#62e5ff"
                    font.pixelSize: 17
                    font.bold: true
                    font.letterSpacing: 3
                }
                Text {
                    text: " / SÉQUENCE DE DÉMARRAGE"
                    color: "#66899b"
                    font.pixelSize: 10
                    anchors.baseline: parent.children[0].baseline
                }
            }

            Rectangle {
                width: parent.width
                height: 1
                color: "#17445a"
            }

            Column {
                width: parent.width
                spacing: 8
                Repeater {
                    model: root.bootMessages.slice(0, root.bootIndex)
                    delegate: Text {
                        width: parent.width
                        text: modelData
                        color: modelData.indexOf("[READY]") === 0 ? "#78f0b0" :
                               modelData.indexOf("[NET]") === 0 ? "#ffc766" : "#9bc5d7"
                        font.family: "Consolas"
                        font.pixelSize: 11
                        opacity: 0.95
                    }
                }
            }

            Item { width: 1; height: 1 }

            Text {
                text: "INITIALISATION EN COURS"
                color: "#416b80"
                font.family: "Consolas"
                font.pixelSize: 9
                font.letterSpacing: 2
            }
            Rectangle {
                width: parent.width
                height: 2
                color: "#102a39"
                Rectangle {
                    width: parent.width * (root.bootIndex / root.bootMessages.length)
                    height: parent.height
                    color: "#55dfff"
                    Behavior on width { NumberAnimation { duration: 180 } }
                }
            }
        }
    }

    Item {
        anchors.fill: parent
        visible: root.startupComplete

        Rectangle {
            width: 86
            height: 86
            radius: 43
            anchors.centerIn: parent
            color: "#071522"
            border.width: 1
            border.color: root.stateColor
            opacity: 0.96

            Rectangle {
                width: 70
                height: 70
                radius: 35
                anchors.centerIn: parent
                color: "transparent"
                border.width: 1
                border.color: root.stateColor
                opacity: 0.55

                RotationAnimation on rotation {
                    from: 0
                    to: 360
                    duration: 9000
                    loops: Animation.Infinite
                }
            }

            Rectangle {
                width: 42
                height: 42
                radius: 21
                anchors.centerIn: parent
                color: root.stateColor
                opacity: controller.state === "listening" || controller.state === "speaking" ? 0.30 : 0.16
                border.width: 1
                border.color: root.stateColor

                SequentialAnimation on scale {
                    running: controller.state === "listening" || controller.state === "thinking"
                    loops: Animation.Infinite
                    NumberAnimation { to: 1.13; duration: 550; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 0.94; duration: 550; easing.type: Easing.InOutSine }
                }
            }

            Rectangle {
                width: 12
                height: 12
                radius: 6
                anchors.centerIn: parent
                color: root.stateColor
            }
        }

        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            drag.target: root
            drag.axis: Drag.XAndYAxis
            onClicked: controller.toggleMicrophone()
            ToolTip.visible: containsMouse
            ToolTip.text: controller.microphoneEnabled
                           ? "JARVIS — " + controller.status + "\nCliquer pour couper le microphone"
                           : "JARVIS — microphone coupé\nCliquer pour réactiver"
            ToolTip.delay: 500
        }
    }

    Shortcut {
        sequence: "Escape"
        onActivated: Qt.quit()
    }

    onClosing: controller.stop()
}
