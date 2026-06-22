import path from 'path'
import { fileURLToPath } from 'url'
import { buildConfig } from 'payload'
import { sqliteAdapter } from '@payloadcms/db-sqlite'
import { postgresAdapter } from '@payloadcms/db-postgres'
import { s3Storage } from '@payloadcms/storage-s3'
import { lexicalEditor } from '@payloadcms/richtext-lexical'

import { Posts } from './collections/Posts'
import { Sections } from './collections/Sections'
import { Galleries } from './collections/Galleries'
import { Pages } from './collections/Pages'
import { Media } from './collections/Media'
import { Users } from './collections/Users'

const filename = fileURLToPath(import.meta.url)
const dirname = path.dirname(filename)

// Serverless (Amplify): Postgres/Aurora + S3 media. Local dev: SQLite + disk.
// Selected purely by env, so neither path disturbs the other.
const db = process.env.DATABASE_URI
  ? postgresAdapter({ pool: { connectionString: process.env.DATABASE_URI } })
  : sqliteAdapter({ client: { url: `file:${path.resolve(dirname, '../blancopop.db')}` } })

const plugins = process.env.S3_BUCKET
  ? [
      s3Storage({
        collections: { media: true },
        bucket: process.env.S3_BUCKET,
        config: {
          region: process.env.S3_REGION,
          // omit credentials to use the Lambda execution role (no keys in env)
          ...(process.env.S3_ACCESS_KEY_ID && process.env.S3_SECRET_ACCESS_KEY
            ? { credentials: { accessKeyId: process.env.S3_ACCESS_KEY_ID, secretAccessKey: process.env.S3_SECRET_ACCESS_KEY } }
            : {}),
        },
      }),
    ]
  : []

export default buildConfig({
  admin: { user: 'users' },
  editor: lexicalEditor({}),
  collections: [Users, Posts, Sections, Galleries, Pages, Media],
  secret: process.env.PAYLOAD_SECRET ?? 'blancopop-local-secret-change-me',
  typescript: { outputFile: path.resolve(dirname, 'payload-types.ts') },
  db,
  plugins,
})
