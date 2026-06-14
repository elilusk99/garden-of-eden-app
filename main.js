const { app, BrowserWindow, ipcMain } = require('electron')
const path = require('path')

let win

const gotLock = app.requestSingleInstanceLock()
if (!gotLock) { app.quit() }

app.on('second-instance', () => {
  if (win) { win.show(); win.focus() }
})

app.whenReady().then(() => {
  win = new BrowserWindow({
    width: 1000, height: 780,
    title: 'Garden of Eden',
    webPreferences: {
      webSecurity: false,
      preload: path.join(__dirname, 'preload.js'),
    },
  })

  win.loadFile('index.html')

  // Hide instead of quit so the window can be restored
  win.on('close', (e) => {
    e.preventDefault()
    win.hide()
  })

  ipcMain.handle('quit', () => app.exit(0))
})
