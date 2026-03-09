import { useState, useEffect, useCallback, useRef } from 'react';
import {
  fetchDocuments,
  uploadDocument,
  deleteDocument,
} from '../api/client';

/**
 * Hook that manages the document list, upload progress, and deletion
 * for the RAG document store.
 *
 * State exposed:
 *  - documents       {Array}       Current list of documents from the backend.
 *  - uploading       {boolean}     True while a file upload is in flight.
 *  - uploadProgress  {number}      0-100 percentage of the current upload.
 *  - error           {string|null} Latest error message, cleared on next action.
 *
 * Actions:
 *  - uploadDocument(file)   Upload a file with progress, refresh list on success.
 *  - deleteDocument(id)     Delete a document and refresh the list.
 *  - refreshDocuments()     Manually re-fetch the full documents list.
 */
export default function useDocuments() {
  const [documents, setDocuments] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState(null);

  // Guard against state updates after unmount.
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  // ── Fetch the documents list ───────────────────────────────────────────────

  const refreshDocuments = useCallback(async () => {
    try {
      const data = await fetchDocuments();
      if (!mountedRef.current) return;
      // Backend returns { documents: [...], total: N }.
      const docs = Array.isArray(data)
        ? data
        : Array.isArray(data?.documents)
          ? data.documents
          : [];
      setDocuments(docs);
    } catch (err) {
      if (!mountedRef.current) return;
      setError(err.message || 'Failed to fetch documents.');
    }
  }, []);

  // Fetch on mount.
  useEffect(() => {
    refreshDocuments();
  }, [refreshDocuments]);

  // ── Upload a file with progress tracking ───────────────────────────────────

  const upload = useCallback(
    async (file) => {
      if (!file) return;

      setUploading(true);
      setUploadProgress(0);
      setError(null);

      try {
        const result = await uploadDocument(file, (pct) => {
          if (mountedRef.current) {
            setUploadProgress(pct);
          }
        });

        if (!mountedRef.current) return result;

        // Upload accepted -- refresh list so the new document appears.
        setUploadProgress(100);
        await refreshDocuments();

        return result;
      } catch (err) {
        if (mountedRef.current) {
          setError(err.message || 'Upload failed.');
        }
        throw err; // re-throw so callers can react if needed
      } finally {
        if (mountedRef.current) {
          setUploading(false);
        }
      }
    },
    [refreshDocuments],
  );

  // ── Delete a document ──────────────────────────────────────────────────────

  const remove = useCallback(
    async (documentId) => {
      setError(null);

      try {
        await deleteDocument(documentId);
        if (!mountedRef.current) return;

        // Optimistically remove locally, then refresh from server.
        setDocuments((prev) => prev.filter((d) => d.id !== documentId));
        await refreshDocuments();
      } catch (err) {
        if (mountedRef.current) {
          setError(err.message || 'Failed to delete document.');
        }
        throw err;
      }
    },
    [refreshDocuments],
  );

  // ── Public API ─────────────────────────────────────────────────────────────

  return {
    documents,
    uploading,
    uploadProgress,
    error,
    uploadDocument: upload,
    deleteDocument: remove,
    refreshDocuments,
  };
}
