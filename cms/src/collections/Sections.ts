import type { CollectionConfig } from 'payload'
import { revalidateAfterChange, revalidateAfterDelete } from '../hooks/revalidate'

// Top-level nav sections: moda, arte, diseño, tips, entretenimiento, música, diversión, bienestar
export const Sections: CollectionConfig = {
  slug: 'sections',
  admin: { useAsTitle: 'name' },
  hooks: { afterChange: [revalidateAfterChange], afterDelete: [revalidateAfterDelete] },
  fields: [
    { name: 'name', type: 'text', required: true },
    { name: 'slug', type: 'text', required: true, unique: true },
  ],
}
