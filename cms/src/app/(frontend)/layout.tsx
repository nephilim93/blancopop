import React from 'react'
import { Playfair_Display, Inter } from 'next/font/google'
import './styles.css'

// Editorial pairing: serif headlines + clean sans body. next/font is built in, no new dep.
const serif = Playfair_Display({ subsets: ['latin'], weight: ['500', '600'], variable: '--font-serif' })
const sans = Inter({ subsets: ['latin'], variable: '--font-sans' })

export const metadata = {
  title: 'blancopop',
  description: 'Moda, arte, diseño y cultura.',
}

export default function FrontendLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es" className={`${serif.variable} ${sans.variable}`}>
      <body>{children}</body>
    </html>
  )
}
