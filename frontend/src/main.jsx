// Modified for the offline replay plotting interface.
import React from 'react'
import ReactDOM from 'react-dom/client'
import '@fontsource/big-shoulders-display/latin-700'
import '@fontsource/instrument-sans/latin-400.css'
import '@fontsource/instrument-sans/latin-600.css'
import '@fontsource/jetbrains-mono/latin-400.css'
import App from './App.jsx'
import './plot.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode><App /></React.StrictMode>,
)
