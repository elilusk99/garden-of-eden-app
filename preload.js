const { contextBridge, ipcRenderer } = require('electron')

contextBridge.exposeInMainWorld('garden', {
  quit: () => ipcRenderer.invoke('quit'),
})
