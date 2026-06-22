import type { CollectionConfig } from 'payload'
import { revalidateAfterChange, revalidateAfterDelete } from '../hooks/revalidate'

// Photo galleries — galeriasview/* (paris, milan, london, sao paulo, rio)
export const Galleries: CollectionConfig = {
  slug: 'galleries',
  admin: { useAsTitle: 'title' },
  hooks: { afterChange: [revalidateAfterChange], afterDelete: [revalidateAfterDelete] },
  fields: [
    { name: 'title', type: 'text', required: true },
    { name: 'slug', type: 'text', required: true, unique: true },
    {
      name: 'images',
      type: 'array',
      fields: [
        { name: 'image', type: 'upload', relationTo: 'media' },
        { name: 'caption', type: 'text' },
      ],
    },
    { name: 'originalUrl', type: 'text', admin: { readOnly: true } },
    { name: 'waybackTimestamp', type: 'text', admin: { readOnly: true } },
  ],
}
