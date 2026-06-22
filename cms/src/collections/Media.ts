import type { CollectionConfig } from 'payload'

export const Media: CollectionConfig = {
  slug: 'media',
  access: { read: () => true }, // public site needs anonymous image reads
  upload: { staticDir: '../media' },
  fields: [
    { name: 'alt', type: 'text' },
    { name: 'caption', type: 'text' },
    { name: 'originalUrl', type: 'text', admin: { readOnly: true } },
  ],
}
