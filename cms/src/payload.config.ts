import path from 'path'
import { fileURLToPath } from 'url'
import { buildConfig } from 'payload'
import { sqliteAdapter } from '@payloadcms/db-sqlite'
import { lexicalEditor } from '@payloadcms/richtext-lexical'

import { Posts } from './collections/Posts'
import { Sections } from './collections/Sections'
import { Galleries } from './collections/Galleries'
import { Pages } from './collections/Pages'
import { Media } from './collections/Media'
import { Users } from './collections/Users'

const filename = fileURLToPath(import.meta.url)
const dirname = path.dirname(filename)

export default buildConfig({
  admin: { user: 'users' },
  editor: lexicalEditor({}),
  collections: [Users, Posts, Sections, Galleries, Pages, Media],
  secret: process.env.PAYLOAD_SECRET ?? 'blancopop-local-secret-change-me',
  typescript: { outputFile: path.resolve(dirname, 'payload-types.ts') },
  db: sqliteAdapter({
    client: { url: `file:${path.resolve(dirname, '../blancopop.db')}` },
  }),
})
