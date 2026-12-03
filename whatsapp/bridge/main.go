package main

import (
	"context"
	"database/sql"
	"encoding/base64"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"math/rand"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"reflect"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"

	_ "github.com/mattn/go-sqlite3"
	"github.com/mdp/qrterminal"
	"rsc.io/qr"

	"bytes"

	"go.mau.fi/whatsmeow"
	waProto "go.mau.fi/whatsmeow/binary/proto"
	"go.mau.fi/whatsmeow/store/sqlstore"
	"go.mau.fi/whatsmeow/types"
	"go.mau.fi/whatsmeow/types/events"
	waLog "go.mau.fi/whatsmeow/util/log"
	"google.golang.org/protobuf/proto"
)

var (
	webhookURL   string
	webhookMutex sync.RWMutex
)

func setWebhookURL(u string) {
	webhookMutex.Lock()
	defer webhookMutex.Unlock()
	webhookURL = u
}

func getWebhookURL() string {
	webhookMutex.RLock()
	defer webhookMutex.RUnlock()
	return webhookURL
}

func dispatchWebhook(data map[string]interface{}) {
	u := getWebhookURL()
	if u == "" {
		return
	}
	go func() {
		b, err := json.Marshal(data)
		if err != nil {
			return
		}
		client := &http.Client{Timeout: 5 * time.Second}
		_, _ = client.Post(u, "application/json", bytes.NewReader(b))
	}()
}

// Message represents a chat message for our client
type Message struct {
	Time      time.Time
	Sender    string
	Content   string
	IsFromMe  bool
	MediaType string
	Filename  string
}

// Database handler for storing message history
type MessageStore struct {
	db *sql.DB
}

// Initialize message store
func NewMessageStore() (*MessageStore, error) {
	// Create directory for database if it doesn't exist
	if err := os.MkdirAll("store", 0755); err != nil {
		return nil, fmt.Errorf("failed to create store directory: %v", err)
	}

	// Open SQLite database for messages
	db, err := sql.Open("sqlite3", "file:store/messages.db?_foreign_keys=on")
	if err != nil {
		return nil, fmt.Errorf("failed to open message database: %v", err)
	}

	// Create tables if they don't exist
	_, err = db.Exec(`
		CREATE TABLE IF NOT EXISTS chats (
			jid TEXT PRIMARY KEY,
			name TEXT,
			last_message_time TIMESTAMP
		);
		
		CREATE TABLE IF NOT EXISTS messages (
			id TEXT,
			chat_jid TEXT,
			sender TEXT,
			content TEXT,
			timestamp TIMESTAMP,
			is_from_me BOOLEAN,
			media_type TEXT,
			filename TEXT,
			url TEXT,
			media_key BLOB,
			file_sha256 BLOB,
			file_enc_sha256 BLOB,
			file_length INTEGER,
			PRIMARY KEY (id, chat_jid),
			FOREIGN KEY (chat_jid) REFERENCES chats(jid)
		);
	`)
	if err != nil {
		db.Close()
		return nil, fmt.Errorf("failed to create tables: %v", err)
	}

	return &MessageStore{db: db}, nil
}

// Close the database connection
func (store *MessageStore) Close() error {
	return store.db.Close()
}

// Store a chat in the database
func (store *MessageStore) StoreChat(jid, name string, lastMessageTime time.Time) error {
	_, err := store.db.Exec(
		"INSERT OR REPLACE INTO chats (jid, name, last_message_time) VALUES (?, ?, ?)",
		jid, name, lastMessageTime,
	)
	return err
}

// Store a message in the database
func (store *MessageStore) StoreMessage(id, chatJID, sender, content string, timestamp time.Time, isFromMe bool,
	mediaType, filename, url string, mediaKey, fileSHA256, fileEncSHA256 []byte, fileLength uint64) error {
	// Only store if there's actual content or media
	if content == "" && mediaType == "" {
		return nil
	}

	_, err := store.db.Exec(
		`INSERT OR REPLACE INTO messages 
		(id, chat_jid, sender, content, timestamp, is_from_me, media_type, filename, url, media_key, file_sha256, file_enc_sha256, file_length) 
		VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		id, chatJID, sender, content, timestamp, isFromMe, mediaType, filename, url, mediaKey, fileSHA256, fileEncSHA256, fileLength,
	)
	return err
}

// Get messages from a chat
func (store *MessageStore) GetMessages(chatJID string, limit int) ([]Message, error) {
	rows, err := store.db.Query(
		"SELECT sender, content, timestamp, is_from_me, media_type, filename FROM messages WHERE chat_jid = ? ORDER BY timestamp DESC LIMIT ?",
		chatJID, limit,
	)
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	var messages []Message
	for rows.Next() {
		var msg Message
		var timestamp time.Time
		err := rows.Scan(&msg.Sender, &msg.Content, &timestamp, &msg.IsFromMe, &msg.MediaType, &msg.Filename)
		if err != nil {
			return nil, err
		}
		msg.Time = timestamp
		messages = append(messages, msg)
	}

	return messages, nil
}

// Get all chats
func (store *MessageStore) GetChats() (map[string]time.Time, error) {
	rows, err := store.db.Query("SELECT jid, last_message_time FROM chats ORDER BY last_message_time DESC")
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	chats := make(map[string]time.Time)
	for rows.Next() {
		var jid string
		var lastMessageTime time.Time
		err := rows.Scan(&jid, &lastMessageTime)
		if err != nil {
			return nil, err
		}
		chats[jid] = lastMessageTime
	}

	return chats, nil
}

// Extract text content from a message
func extractTextContent(msg *waProto.Message) string {
	if msg == nil {
		return ""
	}

	// Try standard text conversation
	if text := msg.GetConversation(); text != "" {
		return text
	} else if extendedText := msg.GetExtendedTextMessage(); extendedText != nil {
		return extendedText.GetText()
	}

	// Extract caption if message is an image with text
	if img := msg.GetImageMessage(); img != nil && img.GetCaption() != "" {
		return img.GetCaption()
	}

	// Extract caption if message is a video with text
	if vid := msg.GetVideoMessage(); vid != nil && vid.GetCaption() != "" {
		return vid.GetCaption()
	}

	// Extract caption if message is a document with text
	if doc := msg.GetDocumentMessage(); doc != nil && doc.GetCaption() != "" {
		return doc.GetCaption()
	}

	return ""
}

// SendMessageResponse represents the response for the send message API
type SendMessageResponse struct {
	Success bool   `json:"success"`
	Message string `json:"message"`
}

// SendMessageRequest represents the request body for the send message API
type SendMessageRequest struct {
	Recipient     string   `json:"recipient"`
	GroupId       string   `json:"groupId,omitempty"`
	Message       string   `json:"message"`
	MediaPath     string   `json:"media_path,omitempty"`
	MediaBase64   string   `json:"media_base64,omitempty"`
	MediaFilename string   `json:"media_filename,omitempty"`
	ReplyToID     string   `json:"reply_to_id,omitempty"`
	ReplyToSender string   `json:"reply_to_sender,omitempty"`
	ReplyToText   string   `json:"reply_to_text,omitempty"`
	Mentions      []string `json:"mentions,omitempty"`
	Forwarded     bool     `json:"forwarded,omitempty"`
}

// ForwardMessageRequest represents the request body for forwarding a stored message
type ForwardMessageRequest struct {
	SourceChatJID string `json:"source_chat_jid"`
	MessageID     string `json:"message_id"`
	TargetJID     string `json:"target_jid"`
}

type ReactRequest struct {
	ChatJID   string `json:"chat_jid"`
	MessageID string `json:"message_id"`
	Emoji     string `json:"emoji"`
	Sender    string `json:"sender,omitempty"`
}

// Function to send a WhatsApp message with support for replies, mentions, base64 media, and channels
func sendWhatsAppMessage(client *whatsmeow.Client, messageStore *MessageStore, req SendMessageRequest) (bool, string) {
	if !client.IsConnected() {
		return false, "Not connected to WhatsApp"
	}

	recipient := strings.TrimSpace(req.Recipient)
	if recipient == "" && req.GroupId != "" {
		recipient = strings.TrimSpace(req.GroupId)
	}
	if recipient == "" {
		return false, "Recipient or groupId is required"
	}

	// Create JID for recipient
	var recipientJID types.JID
	var err error

	if recipient == "status" || recipient == "status@broadcast" {
		recipientJID = types.StatusBroadcastJID
	} else if strings.Contains(recipient, "@") {
		recipientJID, err = types.ParseJID(recipient)
		if err != nil {
			return false, fmt.Sprintf("Error parsing JID: %v", err)
		}
	} else {
		recipientJID = types.JID{
			User:   recipient,
			Server: "s.whatsapp.net",
		}
	}

	isNewsletter := recipientJID.Server == types.NewsletterServer

	// Build ContextInfo for quoted replies and @mentions
	var contextInfo *waProto.ContextInfo
	if req.ReplyToID != "" || len(req.Mentions) > 0 {
		contextInfo = &waProto.ContextInfo{}
		if req.ReplyToID != "" {
			contextInfo.StanzaID = proto.String(req.ReplyToID)
			replySender := req.ReplyToSender
			replyText := req.ReplyToText
			if messageStore != nil && (replySender == "" || replyText == "") {
				var dbSender, dbContent string
				err := messageStore.db.QueryRow("SELECT sender, content FROM messages WHERE id = ? LIMIT 1", req.ReplyToID).Scan(&dbSender, &dbContent)
				if err == nil {
					if replySender == "" {
						replySender = dbSender
					}
					if replyText == "" {
						replyText = dbContent
					}
				}
			}
			if replySender != "" {
				if !strings.Contains(replySender, "@") {
					replySender = replySender + "@s.whatsapp.net"
				}
				contextInfo.Participant = proto.String(replySender)
			}
			if replyText != "" {
				contextInfo.QuotedMessage = &waProto.Message{
					Conversation: proto.String(replyText),
				}
			}
		}

		if len(req.Mentions) > 0 {
			var cleanMentions []string
			for _, m := range req.Mentions {
				cm := strings.TrimSpace(m)
				if cm != "" {
					if !strings.Contains(cm, "@") {
						cm = cm + "@s.whatsapp.net"
					}
					cleanMentions = append(cleanMentions, cm)
				}
			}
			contextInfo.MentionedJID = cleanMentions
		}
	}

	// Mark as forwarded when requested (receiver sees the "Forwarded" label)
	if req.Forwarded {
		if contextInfo == nil {
			contextInfo = &waProto.ContextInfo{}
		}
		contextInfo.IsForwarded = proto.Bool(true)
		contextInfo.ForwardingScore = proto.Uint32(1)
	}

	// Prepare media bytes if provided
	var mediaData []byte
	filename := req.MediaFilename
	if req.MediaBase64 != "" {
		mediaData, err = base64.StdEncoding.DecodeString(req.MediaBase64)
		if err != nil {
			return false, fmt.Sprintf("Error decoding base64 media: %v", err)
		}
		if filename == "" {
			filename = "upload.jpg"
		}
	} else if req.MediaPath != "" {
		mediaData, err = os.ReadFile(req.MediaPath)
		if err != nil {
			return false, fmt.Sprintf("Error reading media file: %v", err)
		}
		if filename == "" {
			filename = filepath.Base(req.MediaPath)
		}
	}

	// If we have media
	if len(mediaData) > 0 {
		fileExt := strings.ToLower(filepath.Ext(filename))
		if strings.HasPrefix(fileExt, ".") {
			fileExt = fileExt[1:]
		}

		var mediaType whatsmeow.MediaType
		var mimeType string

		switch fileExt {
		case "jpg", "jpeg":
			mediaType = whatsmeow.MediaImage
			mimeType = "image/jpeg"
		case "png":
			mediaType = whatsmeow.MediaImage
			mimeType = "image/png"
		case "gif":
			mediaType = whatsmeow.MediaImage
			mimeType = "image/gif"
		case "webp":
			mediaType = whatsmeow.MediaImage
			mimeType = "image/webp"
		case "ogg", "opus":
			mediaType = whatsmeow.MediaAudio
			mimeType = "audio/ogg; codecs=opus"
		case "mp3":
			mediaType = whatsmeow.MediaAudio
			mimeType = "audio/mpeg"
		case "mp4":
			mediaType = whatsmeow.MediaVideo
			mimeType = "video/mp4"
		case "avi":
			mediaType = whatsmeow.MediaVideo
			mimeType = "video/avi"
		case "mov":
			mediaType = whatsmeow.MediaVideo
			mimeType = "video/quicktime"
		case "pdf":
			mediaType = whatsmeow.MediaDocument
			mimeType = "application/pdf"
		default:
			mediaType = whatsmeow.MediaDocument
			mimeType = "application/octet-stream"
		}

		if isNewsletter {
			resp, err := client.UploadNewsletter(context.Background(), mediaData, mediaType)
			if err != nil {
				return false, fmt.Sprintf("Error uploading newsletter media: %v", err)
			}
			msg := &waProto.Message{}
			switch mediaType {
			case whatsmeow.MediaImage:
				msg.ImageMessage = &waProto.ImageMessage{
					Caption:    proto.String(req.Message),
					Mimetype:   proto.String(mimeType),
					URL:        &resp.URL,
					DirectPath: &resp.DirectPath,
					FileSHA256: resp.FileSHA256,
					FileLength: &resp.FileLength,
				}
			default:
				msg.DocumentMessage = &waProto.DocumentMessage{
					Title:      proto.String(filename),
					Caption:    proto.String(req.Message),
					Mimetype:   proto.String(mimeType),
					URL:        &resp.URL,
					DirectPath: &resp.DirectPath,
					FileSHA256: resp.FileSHA256,
					FileLength: &resp.FileLength,
				}
			}
			_, err = client.SendMessage(context.Background(), recipientJID, msg, whatsmeow.SendRequestExtra{MediaHandle: resp.Handle})
			if err != nil {
				return false, fmt.Sprintf("Error posting media to channel: %v", err)
			}
			return true, fmt.Sprintf("Media message posted to channel %s", recipient)
		}

		resp, err := client.Upload(context.Background(), mediaData, mediaType)
		if err != nil {
			return false, fmt.Sprintf("Error uploading media: %v", err)
		}

		msg := &waProto.Message{}
		switch mediaType {
		case whatsmeow.MediaImage:
			msg.ImageMessage = &waProto.ImageMessage{
				Caption:       proto.String(req.Message),
				Mimetype:      proto.String(mimeType),
				URL:           &resp.URL,
				DirectPath:    &resp.DirectPath,
				MediaKey:      resp.MediaKey,
				FileEncSHA256: resp.FileEncSHA256,
				FileSHA256:    resp.FileSHA256,
				FileLength:    &resp.FileLength,
				ContextInfo:   contextInfo,
			}
		case whatsmeow.MediaAudio:
			var seconds uint32 = 10
			var waveform []byte = nil
			if strings.Contains(mimeType, "ogg") {
				analyzedSeconds, analyzedWaveform, err := analyzeOggOpus(mediaData)
				if err == nil {
					seconds = analyzedSeconds
					waveform = analyzedWaveform
				}
			}
			msg.AudioMessage = &waProto.AudioMessage{
				Mimetype:      proto.String(mimeType),
				URL:           &resp.URL,
				DirectPath:    &resp.DirectPath,
				MediaKey:      resp.MediaKey,
				FileEncSHA256: resp.FileEncSHA256,
				FileSHA256:    resp.FileSHA256,
				FileLength:    &resp.FileLength,
				Seconds:       proto.Uint32(seconds),
				PTT:           proto.Bool(true),
				Waveform:      waveform,
				ContextInfo:   contextInfo,
			}
		case whatsmeow.MediaVideo:
			msg.VideoMessage = &waProto.VideoMessage{
				Caption:       proto.String(req.Message),
				Mimetype:      proto.String(mimeType),
				URL:           &resp.URL,
				DirectPath:    &resp.DirectPath,
				MediaKey:      resp.MediaKey,
				FileEncSHA256: resp.FileEncSHA256,
				FileSHA256:    resp.FileSHA256,
				FileLength:    &resp.FileLength,
				ContextInfo:   contextInfo,
			}
		case whatsmeow.MediaDocument:
			msg.DocumentMessage = &waProto.DocumentMessage{
				Title:         proto.String(filename),
				Caption:       proto.String(req.Message),
				Mimetype:      proto.String(mimeType),
				URL:           &resp.URL,
				DirectPath:    &resp.DirectPath,
				MediaKey:      resp.MediaKey,
				FileEncSHA256: resp.FileEncSHA256,
				FileSHA256:    resp.FileSHA256,
				FileLength:    &resp.FileLength,
				ContextInfo:   contextInfo,
			}
		}

		_, err = client.SendMessage(context.Background(), recipientJID, msg)
		if err != nil {
			return false, fmt.Sprintf("Error sending media message: %v", err)
		}
		return true, fmt.Sprintf("Media message sent to %s", recipient)
	}

	// Text message branch
	msg := &waProto.Message{}
	if recipientJID == types.StatusBroadcastJID {
		msg.ExtendedTextMessage = &waProto.ExtendedTextMessage{
			Text:           proto.String(req.Message),
			BackgroundArgb: proto.Uint32(0xFF1E1E2E),
		}
	} else if isNewsletter {
		msg.Conversation = proto.String(req.Message)
	} else if contextInfo != nil {
		msg.ExtendedTextMessage = &waProto.ExtendedTextMessage{
			Text:        proto.String(req.Message),
			ContextInfo: contextInfo,
		}
	} else {
		msg.Conversation = proto.String(req.Message)
	}

	_, err = client.SendMessage(context.Background(), recipientJID, msg)
	if err != nil {
		return false, fmt.Sprintf("Error sending message: %v", err)
	}

	return true, fmt.Sprintf("Message sent to %s", recipient)
}

// forwardStoredMessage loads a message from the store and re-sends it to the
// target chat with the forwarded flag, like a manual forward in the app.
// Text and media both work; the message must already be in the store.
func forwardStoredMessage(client *whatsmeow.Client, messageStore *MessageStore, req ForwardMessageRequest) (bool, string) {
	if !client.IsConnected() {
		return false, "Not connected to WhatsApp"
	}
	var content, mediaType, filename string
	err := messageStore.db.QueryRow(
		"SELECT COALESCE(content, ''), COALESCE(media_type, ''), COALESCE(filename, '') FROM messages WHERE id = ? AND chat_jid = ?",
		req.MessageID, req.SourceChatJID,
	).Scan(&content, &mediaType, &filename)
	if err != nil {
		if err == sql.ErrNoRows {
			return false, fmt.Sprintf("Message %s not found in store for chat %s", req.MessageID, req.SourceChatJID)
		}
		return false, fmt.Sprintf("Message not found in store: %v", err)
	}
	if mediaType != "" {
		ok, _, _, localPath, err := downloadMedia(client, messageStore, req.MessageID, req.SourceChatJID)
		if !ok {
			return false, fmt.Sprintf("Failed to download media to forward: %v", err)
		}
		return sendWhatsAppMessage(client, messageStore, SendMessageRequest{
			Recipient: req.TargetJID, Message: content, MediaPath: localPath, MediaFilename: filename, Forwarded: true,
		})
	}
	if content == "" {
		return false, "Message has no text or media to forward"
	}
	return sendWhatsAppMessage(client, messageStore, SendMessageRequest{
		Recipient: req.TargetJID, Message: content, Forwarded: true,
	})
}

// Extract media info from a message
func extractMediaInfo(msg *waProto.Message) (mediaType string, filename string, url string, mediaKey []byte, fileSHA256 []byte, fileEncSHA256 []byte, fileLength uint64) {
	if msg == nil {
		return "", "", "", nil, nil, nil, 0
	}

	// Check for image message
	if img := msg.GetImageMessage(); img != nil {
		return "image", "image_" + time.Now().Format("20060102_150405") + ".jpg",
			img.GetURL(), img.GetMediaKey(), img.GetFileSHA256(), img.GetFileEncSHA256(), img.GetFileLength()
	}

	// Check for video message
	if vid := msg.GetVideoMessage(); vid != nil {
		return "video", "video_" + time.Now().Format("20060102_150405") + ".mp4",
			vid.GetURL(), vid.GetMediaKey(), vid.GetFileSHA256(), vid.GetFileEncSHA256(), vid.GetFileLength()
	}

	// Check for audio message
	if aud := msg.GetAudioMessage(); aud != nil {
		return "audio", "audio_" + time.Now().Format("20060102_150405") + ".ogg",
			aud.GetURL(), aud.GetMediaKey(), aud.GetFileSHA256(), aud.GetFileEncSHA256(), aud.GetFileLength()
	}

	// Check for document message
	if doc := msg.GetDocumentMessage(); doc != nil {
		filename := doc.GetFileName()
		if filename == "" {
			filename = "document_" + time.Now().Format("20060102_150405")
		}
		return "document", filename,
			doc.GetURL(), doc.GetMediaKey(), doc.GetFileSHA256(), doc.GetFileEncSHA256(), doc.GetFileLength()
	}

	return "", "", "", nil, nil, nil, 0
}

// Handle regular incoming messages with media support
func handleMessage(client *whatsmeow.Client, messageStore *MessageStore, msg *events.Message, logger waLog.Logger) {
	// Save message to database
	chatJID := msg.Info.Chat.String()
	sender := msg.Info.Sender.ToNonAD().String()

	// Get appropriate chat name (pass nil for conversation since we don't have one for regular messages)
	name := GetChatName(client, messageStore, msg.Info.Chat, chatJID, nil, sender, logger)

	// Update chat in database with the message timestamp (keeps last message time updated)
	err := messageStore.StoreChat(chatJID, name, msg.Info.Timestamp)
	if err != nil {
		logger.Warnf("Failed to store chat: %v", err)
	}

	// Extract text content
	content := extractTextContent(msg.Message)

	// Extract media info
	mediaType, filename, url, mediaKey, fileSHA256, fileEncSHA256, fileLength := extractMediaInfo(msg.Message)

	// Skip if there's no content and no media
	if content == "" && mediaType == "" {
		return
	}

	// Store message in database
	// Async webhook notification to AI Agent
	dispatchWebhook(map[string]interface{}{
		"id":         msg.Info.ID,
		"chat_jid":   chatJID,
		"chat_name":  name,
		"sender":     sender,
		"push_name":  msg.Info.PushName,
		"content":    content,
		"is_from_me": msg.Info.IsFromMe,
		"is_group":   msg.Info.IsGroup,
		"media_type": mediaType,
		"filename":   filename,
		"timestamp":  msg.Info.Timestamp.Format(time.RFC3339),
	})

	err = messageStore.StoreMessage(
		msg.Info.ID,
		chatJID,
		sender,
		content,
		msg.Info.Timestamp,
		msg.Info.IsFromMe,
		mediaType,
		filename,
		url,
		mediaKey,
		fileSHA256,
		fileEncSHA256,
		fileLength,
	)

	if err != nil {
		logger.Warnf("Failed to store message: %v", err)
	} else {
		// Log message reception
		timestamp := msg.Info.Timestamp.Format("2006-01-02 15:04:05")
		direction := "←"
		if msg.Info.IsFromMe {
			direction = "→"
		}

		// Log based on message type
		if mediaType != "" {
			fmt.Printf("[%s] %s %s: [%s: %s] %s\n", timestamp, direction, sender, mediaType, filename, content)
		} else if content != "" {
			fmt.Printf("[%s] %s %s: %s\n", timestamp, direction, sender, content)
		}
	}
}

// DownloadMediaRequest represents the request body for the download media API
type DownloadMediaRequest struct {
	MessageID string `json:"message_id"`
	ChatJID   string `json:"chat_jid"`
}

// DownloadMediaResponse represents the response for the download media API
type DownloadMediaResponse struct {
	Success  bool   `json:"success"`
	Message  string `json:"message"`
	Filename string `json:"filename,omitempty"`
	Path     string `json:"path,omitempty"`
}

// Store additional media info in the database
func (store *MessageStore) StoreMediaInfo(id, chatJID, url string, mediaKey, fileSHA256, fileEncSHA256 []byte, fileLength uint64) error {
	_, err := store.db.Exec(
		"UPDATE messages SET url = ?, media_key = ?, file_sha256 = ?, file_enc_sha256 = ?, file_length = ? WHERE id = ? AND chat_jid = ?",
		url, mediaKey, fileSHA256, fileEncSHA256, fileLength, id, chatJID,
	)
	return err
}

// Get media info from the database
func (store *MessageStore) GetMediaInfo(id, chatJID string) (string, string, string, []byte, []byte, []byte, uint64, error) {
	var mediaType, filename, url string
	var mediaKey, fileSHA256, fileEncSHA256 []byte
	var fileLength uint64

	err := store.db.QueryRow(
		"SELECT media_type, filename, url, media_key, file_sha256, file_enc_sha256, file_length FROM messages WHERE id = ? AND chat_jid = ?",
		id, chatJID,
	).Scan(&mediaType, &filename, &url, &mediaKey, &fileSHA256, &fileEncSHA256, &fileLength)

	return mediaType, filename, url, mediaKey, fileSHA256, fileEncSHA256, fileLength, err
}

// MediaDownloader implements the whatsmeow.DownloadableMessage interface
type MediaDownloader struct {
	URL           string
	DirectPath    string
	MediaKey      []byte
	FileLength    uint64
	FileSHA256    []byte
	FileEncSHA256 []byte
	MediaType     whatsmeow.MediaType
}

// GetDirectPath implements the DownloadableMessage interface
func (d *MediaDownloader) GetDirectPath() string {
	return d.DirectPath
}

// GetURL implements the DownloadableMessage interface
func (d *MediaDownloader) GetURL() string {
	return d.URL
}

// GetMediaKey implements the DownloadableMessage interface
func (d *MediaDownloader) GetMediaKey() []byte {
	return d.MediaKey
}

// GetFileLength implements the DownloadableMessage interface
func (d *MediaDownloader) GetFileLength() uint64 {
	return d.FileLength
}

// GetFileSHA256 implements the DownloadableMessage interface
func (d *MediaDownloader) GetFileSHA256() []byte {
	return d.FileSHA256
}

// GetFileEncSHA256 implements the DownloadableMessage interface
func (d *MediaDownloader) GetFileEncSHA256() []byte {
	return d.FileEncSHA256
}

// GetMediaType implements the DownloadableMessage interface
func (d *MediaDownloader) GetMediaType() whatsmeow.MediaType {
	return d.MediaType
}

// Function to download media from a message
func downloadMedia(client *whatsmeow.Client, messageStore *MessageStore, messageID, chatJID string) (bool, string, string, string, error) {
	// Query the database for the message
	var mediaType, filename, url string
	var mediaKey, fileSHA256, fileEncSHA256 []byte
	var fileLength uint64
	var err error

	// First, check if we already have this file
	chatDir := fmt.Sprintf("store/%s", strings.ReplaceAll(chatJID, ":", "_"))
	localPath := ""

	// Get media info from the database
	mediaType, filename, url, mediaKey, fileSHA256, fileEncSHA256, fileLength, err = messageStore.GetMediaInfo(messageID, chatJID)

	if err != nil {
		// Try to get basic info if extended info isn't available
		err = messageStore.db.QueryRow(
			"SELECT media_type, filename FROM messages WHERE id = ? AND chat_jid = ?",
			messageID, chatJID,
		).Scan(&mediaType, &filename)

		if err != nil {
			return false, "", "", "", fmt.Errorf("failed to find message: %v", err)
		}
	}

	// Check if this is a media message
	if mediaType == "" {
		return false, "", "", "", fmt.Errorf("not a media message")
	}

	// Create directory for the chat if it doesn't exist
	if err := os.MkdirAll(chatDir, 0755); err != nil {
		return false, "", "", "", fmt.Errorf("failed to create chat directory: %v", err)
	}

	// Generate a local path for the file
	localPath = fmt.Sprintf("%s/%s", chatDir, filename)

	// Get absolute path
	absPath, err := filepath.Abs(localPath)
	if err != nil {
		return false, "", "", "", fmt.Errorf("failed to get absolute path: %v", err)
	}

	// Check if file already exists
	if _, err := os.Stat(localPath); err == nil {
		// File exists, return it
		return true, mediaType, filename, absPath, nil
	}

	// If we don't have all the media info we need, we can't download
	if url == "" || len(mediaKey) == 0 || len(fileSHA256) == 0 || len(fileEncSHA256) == 0 || fileLength == 0 {
		return false, "", "", "", fmt.Errorf("incomplete media information for download")
	}

	fmt.Printf("Attempting to download media for message %s in chat %s...\n", messageID, chatJID)

	// Extract direct path from URL
	directPath := extractDirectPathFromURL(url)

	// Create a downloader that implements DownloadableMessage
	var waMediaType whatsmeow.MediaType
	switch mediaType {
	case "image":
		waMediaType = whatsmeow.MediaImage
	case "video":
		waMediaType = whatsmeow.MediaVideo
	case "audio":
		waMediaType = whatsmeow.MediaAudio
	case "document":
		waMediaType = whatsmeow.MediaDocument
	default:
		return false, "", "", "", fmt.Errorf("unsupported media type: %s", mediaType)
	}

	downloader := &MediaDownloader{
		URL:           url,
		DirectPath:    directPath,
		MediaKey:      mediaKey,
		FileLength:    fileLength,
		FileSHA256:    fileSHA256,
		FileEncSHA256: fileEncSHA256,
		MediaType:     waMediaType,
	}

	// Download the media using whatsmeow client
	mediaData, err := client.Download(context.Background(), downloader)
	if err != nil {
		return false, "", "", "", fmt.Errorf("failed to download media: %v", err)
	}

	// Save the downloaded media to file
	if err := os.WriteFile(localPath, mediaData, 0644); err != nil {
		return false, "", "", "", fmt.Errorf("failed to save media file: %v", err)
	}

	fmt.Printf("Successfully downloaded %s media to %s (%d bytes)\n", mediaType, absPath, len(mediaData))
	return true, mediaType, filename, absPath, nil
}

// Extract direct path from a WhatsApp media URL
func extractDirectPathFromURL(url string) string {
	// The direct path is typically in the URL, we need to extract it
	// Example URL: https://mmg.whatsapp.net/v/t62.7118-24/13812002_698058036224062_3424455886509161511_n.enc?ccb=11-4&oh=...

	// Find the path part after the domain
	parts := strings.SplitN(url, ".net/", 2)
	if len(parts) < 2 {
		return url // Return original URL if parsing fails
	}

	pathPart := parts[1]

	// Remove query parameters
	pathPart = strings.SplitN(pathPart, "?", 2)[0]

	// Create proper direct path format
	return "/" + pathPart
}

var (
	qrCodeMu        sync.RWMutex
	qrStartMu       sync.Mutex
	latestQRCode    string
	qrPairingActive bool
	qrStatus        = "initializing"
	qrLastError     string
)

func setQRState(code string, active bool, status string, lastErr string) {
	qrCodeMu.Lock()
	defer qrCodeMu.Unlock()
	latestQRCode = code
	qrPairingActive = active
	qrStatus = status
	qrLastError = lastErr
}

func getQRState() (code string, active bool, status string, lastErr string) {
	qrCodeMu.RLock()
	defer qrCodeMu.RUnlock()
	return latestQRCode, qrPairingActive, qrStatus, qrLastError
}

func encodeQRDataURL(codeText string) string {
	if codeText == "" {
		return ""
	}
	qrCode, err := qr.Encode(codeText, qr.L)
	if err != nil {
		return ""
	}
	return "data:image/png;base64," + base64.StdEncoding.EncodeToString(qrCode.PNG())
}

// startQRPairing initiates a WhatsApp QR pairing session if the client is logged out.
// Safe to call concurrently; guarded by qrStartMu and qrPairingActive.
func startQRPairing(client *whatsmeow.Client, logger waLog.Logger, force bool) {
	if client == nil {
		return
	}
	qrStartMu.Lock()
	defer qrStartMu.Unlock()

	if !force && client.Store != nil && client.Store.ID != nil {
		return
	}
	_, active, _, _ := getQRState()
	if active && !force {
		return
	}

	if client.IsConnected() {
		client.Disconnect()
	}
	if force && client.Store != nil && client.Store.ID != nil {
		if err := client.Store.Delete(context.Background()); err != nil && logger != nil {
			logger.Warnf("Failed to clear existing device store before re-pairing: %v", err)
		}
	}

	setQRState("", true, "waiting", "")

	qrChan, err := client.GetQRChannel(context.Background())
	if err != nil {
		setQRState("", false, "error", err.Error())
		if logger != nil {
			logger.Warnf("Failed to get QR channel: %v", err)
		}
		return
	}

	if err := client.Connect(); err != nil {
		setQRState("", false, "error", err.Error())
		if logger != nil {
			logger.Warnf("Failed to connect for QR pairing: %v", err)
		}
		return
	}

	go func() {
		for evt := range qrChan {
			switch evt.Event {
			case "code":
				setQRState(evt.Code, true, "qr_ready", "")
				fmt.Println("\nScan this QR code with your WhatsApp app (or open browser at http://localhost:8080):")
				qrterminal.GenerateHalfBlock(evt.Code, qrterminal.L, os.Stdout)
			case "success":
				setQRState("", false, "connected", "")
				fmt.Println("\nSuccessfully connected and authenticated!")
				return
			default:
				errMsg := ""
				if evt.Error != nil {
					errMsg = evt.Error.Error()
				}
				setQRState("", false, evt.Event, errMsg)
				if logger != nil {
					logger.Warnf("QR pairing ended (%s): %s", evt.Event, errMsg)
				}
				return
			}
		}
		_, active, status, errMsg := getQRState()
		if active {
			setQRState("", false, status, errMsg)
		}
	}()
}

func buildAuthStatusPayload(client *whatsmeow.Client) map[string]interface{} {
	connected := false
	loggedIn := false
	phone := ""
	jid := ""
	pushName := ""
	if client != nil {
		connected = client.IsConnected()
		if client.Store != nil && client.Store.ID != nil {
			loggedIn = true
			phone = client.Store.ID.User
			jid = client.Store.ID.String()
			pushName = client.Store.PushName
		}
	}
	qrCode, active, status, lastErr := getQRState()
	if loggedIn && connected {
		status = "connected"
	} else if loggedIn && !connected {
		status = "reconnecting"
	} else if qrCode != "" {
		status = "qr_ready"
	} else if status == "" || status == "connected" {
		status = "logged_out"
	}

	payload := map[string]interface{}{
		"connected":         connected,
		"logged_in":         loggedIn,
		"phone":             phone,
		"jid":               jid,
		"push_name":         pushName,
		"qr_available":      qrCode != "",
		"qr_pairing_active": active,
		"state":             status,
	}
	if lastErr != "" {
		payload["last_error"] = lastErr
	}
	return payload
}

// Start a REST API server to expose the WhatsApp client functionality
func startRESTServer(client *whatsmeow.Client, messageStore *MessageStore, port int) {
	ensureQRIfLoggedOut := func() {
		if client == nil {
			return
		}
		if client.Store != nil && client.Store.ID != nil {
			return
		}
		qrCode, active, _, _ := getQRState()
		if !active && qrCode == "" {
			go startQRPairing(client, client.Log, false)
		}
	}

	// Web Login UI (GET /) & QR-only view (GET /qr)
	http.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" && r.URL.Path != "/qr" {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		w.Header().Set("Cache-Control", "no-store")
		ensureQRIfLoggedOut()

		if r.URL.Path == "/qr" {
			htmlQR := `<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>WhatsApp QR Pairing</title>
<noscript><meta http-equiv="refresh" content="20"></noscript>
<style>
  body{background:#111b21;color:#e9edef;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:16px;box-sizing:border-box;}
  .card{background:#202c33;padding:28px;border-radius:14px;text-align:center;box-shadow:0 8px 30px rgba(0,0,0,0.45);max-width:400px;width:100%;}
  h2{color:#00a884;margin:0 0 12px 0;font-size:20px;}
  ol{text-align:left;line-height:1.65;font-size:13px;color:#d1d7db;padding-left:20px;margin:0 0 16px 0;}
  .qr-box{background:#ffffff;padding:14px;border-radius:10px;display:inline-block;margin:8px 0;}
  .qr-box img{display:block;width:280px;height:280px;image-rendering:pixelated;}
  .hint{color:#8696a0;font-size:12px;margin-top:10px;}
  .btn{background:#00a884;color:#111b21;border:none;border-radius:8px;padding:9px 16px;font-weight:600;cursor:pointer;margin-top:12px;font-size:13px;}
  .btn:hover{background:#06cf9c;}
</style></head><body>
<div class="card" id="qrCard"><h2>Loading WhatsApp status...</h2><p class="hint">Checking connection...</p></div>
<script>
async function pollQR() {
  try {
    const r = await fetch('/api/auth/qr', {cache:'no-store'});
    const d = await r.json();
    const card = document.getElementById('qrCard');
    if (d.logged_in && d.connected) {
      card.innerHTML = '<h2>&#10003; WhatsApp Connected</h2><p style="font-size:14px;color:#d1d7db;">' + (d.push_name ? d.push_name + ' &middot; ' : '') + (d.phone || 'Account linked') + '</p><p class="hint">Session active and persisted.</p>';
      return;
    }
    if (d.logged_in && !d.connected) {
      card.innerHTML = '<h2 style="color:#ffb400;">Reconnecting...</h2><p style="font-size:13px;color:#d1d7db;">Session found for ' + (d.phone || 'account') + '. Re-establishing connection...</p>';
      return;
    }
    if (d.has_qr && d.qr_data_url) {
      card.innerHTML = '<h2>Pair WhatsApp</h2><ol><li>Open WhatsApp on your phone</li><li>Tap <b>Menu</b> or <b>Settings</b> &rarr; <b>Linked Devices</b></li><li>Tap <b>Link a Device</b> and scan this QR code</li></ol><div class="qr-box"><img src="' + d.qr_data_url + '" alt="WhatsApp QR Code"></div><p class="hint">Auto-refreshing live QR until login succeeds...</p>';
      return;
    }
    card.innerHTML = '<h2>Preparing QR Code...</h2><p class="hint">State: ' + (d.state || 'waiting') + (d.last_error ? ' (' + d.last_error + ')' : '') + '</p><button class="btn" onclick="relogin()">Generate Fresh QR</button>';
  } catch (e) {}
}
async function relogin() {
  await fetch('/api/auth/relogin', {method:'POST'});
  pollQR();
}
pollQR();
setInterval(pollQR, 2500);
</script></body></html>`
			w.Write([]byte(htmlQR))
			return
		}

		htmlMain := `<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>WhatsApp Bridge — Login &amp; Connection Status</title>
<style>
  *,*::before,*::after{box-sizing:border-box;margin:0;padding:0;}
  body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#0b141a;color:#e9edef;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;}
  .container{width:100%;max-width:520px;background:#111b21;border:1px solid #222e35;border-radius:16px;padding:28px;box-shadow:0 16px 48px rgba(0,0,0,0.5);}
  .header{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:20px;flex-wrap:wrap;}
  .title-wrap h1{font-size:20px;font-weight:700;color:#25d366;}
  .title-wrap p{font-size:12px;color:#8696a0;margin-top:3px;}
  .badge{display:inline-flex;align-items:center;gap:7px;padding:6px 12px;border-radius:999px;font-size:12px;font-weight:600;}
  .dot{width:8px;height:8px;border-radius:50%;}
  .badge-ok{background:rgba(37,211,102,0.14);color:#25d366;border:1px solid rgba(37,211,102,0.3);}
  .badge-ok .dot{background:#25d366;}
  .badge-warn{background:rgba(255,180,0,0.14);color:#ffb400;border:1px solid rgba(255,180,0,0.3);}
  .badge-warn .dot{background:#ffb400;}
  .badge-err{background:rgba(255,92,114,0.14);color:#ff5c72;border:1px solid rgba(255,92,114,0.3);}
  .badge-err .dot{background:#ff5c72;}
  .panel{background:#202c33;border:1px solid #2a3942;border-radius:12px;padding:22px;}
  .meta-row{display:flex;justify-content:space-between;gap:12px;padding:9px 0;border-bottom:1px solid #2a3942;font-size:13px;}
  .meta-row:last-child{border-bottom:none;}
  .meta-k{color:#8696a0;}
  .meta-v{color:#e9edef;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12px;word-break:break-all;text-align:right;}
  .qr-section{text-align:center;}
  .steps{text-align:left;font-size:13px;line-height:1.7;color:#d1d7db;padding-left:20px;margin-bottom:16px;}
  .qr-box{background:#ffffff;padding:14px;border-radius:12px;display:inline-block;margin:8px 0 12px 0;}
  .qr-box img{display:block;width:280px;height:280px;image-rendering:pixelated;}
  .actions{display:flex;gap:10px;justify-content:center;flex-wrap:wrap;margin-top:12px;}
  .btn{border:none;border-radius:8px;padding:10px 16px;font-size:13px;font-weight:600;cursor:pointer;font-family:inherit;}
  .btn-primary{background:#25d366;color:#0b141a;}
  .btn-primary:hover{background:#20bd5a;}
  .btn-ghost{background:transparent;color:#d1d7db;border:1px solid #374854;}
  .btn-ghost:hover{background:#2a3942;}
  .note{font-size:12px;color:#8696a0;margin-top:12px;text-align:center;}
</style></head><body>
<div class="container">
  <div class="header">
    <div class="title-wrap">
      <h1>WhatsApp Bridge</h1>
      <p>Connection status &amp; QR re-login</p>
    </div>
    <div id="statusBadge"><span class="badge badge-warn"><span class="dot"></span>Checking...</span></div>
  </div>
  <div class="panel" id="mainPanel">
    <p style="font-size:13px;color:#8696a0;text-align:center;">Loading WhatsApp connection status...</p>
  </div>
  <p class="note">Polls <code>/api/auth/status</code> &amp; refreshes QR automatically until login succeeds.</p>
</div>
<script>
let lastQR = '';
async function refreshState() {
  try {
    const r = await fetch('/api/auth/qr', {cache:'no-store'});
    const d = await r.json();
    const badge = document.getElementById('statusBadge');
    const panel = document.getElementById('mainPanel');

    if (d.logged_in && d.connected) {
      lastQR = '';
      badge.innerHTML = '<span class="badge badge-ok"><span class="dot"></span>Connected &amp; Logged In</span>';
      panel.innerHTML =
        '<div class="meta-row"><span class="meta-k">Account</span><span class="meta-v">' + escapeHtml(d.push_name || 'WhatsApp Account') + '</span></div>' +
        '<div class="meta-row"><span class="meta-k">Phone</span><span class="meta-v">' + escapeHtml(d.phone || '—') + '</span></div>' +
        '<div class="meta-row"><span class="meta-k">JID</span><span class="meta-v">' + escapeHtml(d.jid || '—') + '</span></div>' +
        '<div class="meta-row"><span class="meta-k">Session</span><span class="meta-v" style="color:#25d366;">Active (store/whatsapp.db)</span></div>';
      return;
    }

    if (d.logged_in && !d.connected) {
      lastQR = '';
      badge.innerHTML = '<span class="badge badge-warn"><span class="dot"></span>Reconnecting</span>';
      panel.innerHTML =
        '<p style="font-size:14px;margin-bottom:10px;color:#ffb400;font-weight:600;">Session exists — reconnecting to WhatsApp...</p>' +
        '<div class="meta-row"><span class="meta-k">Phone</span><span class="meta-v">' + escapeHtml(d.phone || '—') + '</span></div>' +
        '<div class="meta-row"><span class="meta-k">JID</span><span class="meta-v">' + escapeHtml(d.jid || '—') + '</span></div>';
      return;
    }

    badge.innerHTML = '<span class="badge badge-err"><span class="dot"></span>Logged Out — Scan QR</span>';
    if (d.has_qr && d.qr_data_url) {
      if (lastQR !== d.qr_code) {
        lastQR = d.qr_code;
        panel.innerHTML =
          '<div class="qr-section">' +
            '<ol class="steps">' +
              '<li>Open <strong>WhatsApp</strong> on your phone</li>' +
              '<li>Go to <strong>Settings &rarr; Linked Devices</strong></li>' +
              '<li>Tap <strong>Link a Device</strong> and scan this QR code</li>' +
            '</ol>' +
            '<div class="qr-box"><img src="' + d.qr_data_url + '" alt="WhatsApp QR Code"></div>' +
            '<p style="font-size:12px;color:#8696a0;">QR refreshes automatically when rotated until login succeeds.</p>' +
            '<div class="actions"><button class="btn btn-ghost" onclick="triggerRelogin()">Generate Fresh QR</button></div>' +
          '</div>';
      }
    } else {
      lastQR = '';
      panel.innerHTML =
        '<div class="qr-section">' +
          '<p style="font-size:14px;color:#e9edef;margin-bottom:8px;">Waiting for fresh QR code from WhatsApp...</p>' +
          '<p style="font-size:12px;color:#8696a0;margin-bottom:12px;">State: ' + escapeHtml(d.state || 'waiting') + (d.last_error ? ' &mdash; ' + escapeHtml(d.last_error) : '') + '</p>' +
          '<div class="actions"><button class="btn btn-primary" onclick="triggerRelogin()">Generate Fresh QR</button></div>' +
        '</div>';
    }
  } catch (e) {
    document.getElementById('statusBadge').innerHTML = '<span class="badge badge-err"><span class="dot"></span>Bridge Unreachable</span>';
  }
}

async function triggerRelogin() {
  lastQR = '';
  await fetch('/api/auth/relogin', {method:'POST'});
  setTimeout(refreshState, 600);
}

function escapeHtml(str) {
  return String(str).replace(/[&<>"']/g, s => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[s]));
}

refreshState();
setInterval(refreshState, 2500);
</script></body></html>`
		w.Write([]byte(htmlMain))
	})

	http.HandleFunc("/api/auth/status", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("Cache-Control", "no-store")
		json.NewEncoder(w).Encode(buildAuthStatusPayload(client))
	})

	http.HandleFunc("/api/auth/qr", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("Cache-Control", "no-store")
		ensureQRIfLoggedOut()
		payload := buildAuthStatusPayload(client)
		qrCode, _, _, _ := getQRState()
		payload["has_qr"] = qrCode != ""
		payload["qr_code"] = qrCode
		payload["qr_data_url"] = encodeQRDataURL(qrCode)
		json.NewEncoder(w).Encode(payload)
	})

	http.HandleFunc("/api/auth/qr.png", func(w http.ResponseWriter, r *http.Request) {
		ensureQRIfLoggedOut()
		qrCode, _, _, _ := getQRState()
		if qrCode == "" {
			http.Error(w, "No active QR code", http.StatusNotFound)
			return
		}
		code, err := qr.Encode(qrCode, qr.L)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to encode QR: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "image/png")
		w.Header().Set("Cache-Control", "no-store")
		w.Write(code.PNG())
	})

	http.HandleFunc("/api/auth/relogin", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		force := r.URL.Query().Get("force") == "true"
		if client != nil && client.Store != nil && client.Store.ID != nil && !force {
			w.WriteHeader(http.StatusConflict)
			json.NewEncoder(w).Encode(map[string]interface{}{
				"success":   false,
				"logged_in": true,
				"message":   "Already logged in",
			})
			return
		}
		go startQRPairing(client, client.Log, force)
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success": true,
			"message": "QR pairing started",
		})
	})

	// Unified handler for sending messages (text, quote replies, @mentions, base64 media, channels)
	sendHandler := func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}

		var req SendMessageRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid request format", http.StatusBadRequest)
			return
		}

		if req.Recipient == "" && req.GroupId != "" {
			req.Recipient = req.GroupId
		}

		if req.Recipient == "" {
			http.Error(w, "Recipient is required", http.StatusBadRequest)
			return
		}

		if req.Message == "" && req.MediaPath == "" && req.MediaBase64 == "" {
			http.Error(w, "Message or media is required", http.StatusBadRequest)
			return
		}

		fmt.Println("Sending message to", req.Recipient, "len:", len(req.Message), "replyTo:", req.ReplyToID)

		success, message := sendWhatsAppMessage(client, messageStore, req)
		w.Header().Set("Content-Type", "application/json")
		if !success {
			w.WriteHeader(http.StatusInternalServerError)
		}
		json.NewEncoder(w).Encode(SendMessageResponse{
			Success: success,
			Message: message,
		})
	}
	http.HandleFunc("/api/send", sendHandler)
	http.HandleFunc("/send", sendHandler)

	// Handler for emoji reactions (and reaction removal)
	reactHandler := func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}

		var req ReactRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid request format", http.StatusBadRequest)
			return
		}

		if req.ChatJID == "" || req.MessageID == "" {
			http.Error(w, "chat_jid and message_id are required", http.StatusBadRequest)
			return
		}

		chatJID, err := types.ParseJID(req.ChatJID)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid chat_jid: %v", err), http.StatusBadRequest)
			return
		}

		if chatJID.Server == types.NewsletterServer {
			serverID, err := strconv.Atoi(req.MessageID)
			if err != nil {
				http.Error(w, "Newsletter message_id must be integer server ID", http.StatusBadRequest)
				return
			}
			err = client.NewsletterSendReaction(context.Background(), chatJID, serverID, req.Emoji, "")
			if err != nil {
				http.Error(w, fmt.Sprintf("Failed to react to channel message: %v", err), http.StatusInternalServerError)
				return
			}
		} else {
			ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
			defer cancel()

			var isFromMe bool
			var senderStr string
			_ = messageStore.db.QueryRow("SELECT sender, is_from_me FROM messages WHERE id = ? LIMIT 1", req.MessageID).Scan(&senderStr, &isFromMe)

			var senderJID types.JID
			if !isFromMe {
				if req.Sender != "" {
					senderStr = req.Sender
				}
				if senderStr != "" {
					if strings.Contains(senderStr, "@") {
						senderJID, _ = types.ParseJID(senderStr)
					} else if len(senderStr) >= 14 {
						senderJID = types.JID{User: senderStr, Server: "lid"}
					} else {
						senderJID = types.JID{User: senderStr, Server: "s.whatsapp.net"}
					}
				}
			}
			reactionMsg := client.BuildReaction(chatJID, senderJID, types.MessageID(req.MessageID), req.Emoji)
			_, err = client.SendMessage(ctx, chatJID, reactionMsg)
			if err != nil {
				http.Error(w, fmt.Sprintf("Failed to send reaction: %v", err), http.StatusInternalServerError)
				return
			}
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success": true,
			"message": fmt.Sprintf("Reaction '%s' applied to message %s", req.Emoji, req.MessageID),
		})
	}
	http.HandleFunc("/api/react", reactHandler)
	http.HandleFunc("/react", reactHandler)

	// Handler for listing subscribed channels/newsletters
	channelsHandler := func(w http.ResponseWriter, r *http.Request) {
		if !client.IsConnected() {
			http.Error(w, "Not connected to WhatsApp", http.StatusServiceUnavailable)
			return
		}

		newsletters, err := client.GetSubscribedNewsletters(context.Background())
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to get newsletters: %v", err), http.StatusInternalServerError)
			return
		}

		type ChannelItem struct {
			JID         string `json:"jid"`
			Name        string `json:"name"`
			Description string `json:"description"`
			Role        string `json:"role"`
			Subscribers int    `json:"subscribers"`
			InviteCode  string `json:"invite_code"`
			IsAdmin     bool   `json:"is_admin"`
		}

		var result []ChannelItem
		for _, nl := range newsletters {
			role := ""
			isAdmin := false
			if nl.ViewerMeta != nil {
				role = string(nl.ViewerMeta.Role)
				rLower := strings.ToLower(role)
				if rLower == "admin" || rLower == "owner" {
					isAdmin = true
				}
			}
			result = append(result, ChannelItem{
				JID:         nl.ID.String(),
				Name:        nl.ThreadMeta.Name.Text,
				Description: nl.ThreadMeta.Description.Text,
				Role:        role,
				Subscribers: nl.ThreadMeta.SubscriberCount,
				InviteCode:  nl.ThreadMeta.InviteCode,
				IsAdmin:     isAdmin,
			})
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":  true,
			"count":    len(result),
			"channels": result,
		})
	}
	http.HandleFunc("/api/channels", channelsHandler)
	http.HandleFunc("/channels", channelsHandler)

	// Handler for downloading media
	http.HandleFunc("/api/download", func(w http.ResponseWriter, r *http.Request) {
		// Only allow POST requests
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}

		// Parse the request body
		var req DownloadMediaRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid request format", http.StatusBadRequest)
			return
		}

		// Validate request
		if req.MessageID == "" || req.ChatJID == "" {
			http.Error(w, "Message ID and Chat JID are required", http.StatusBadRequest)
			return
		}

		// Download the media
		success, mediaType, filename, path, err := downloadMedia(client, messageStore, req.MessageID, req.ChatJID)

		// Set response headers
		w.Header().Set("Content-Type", "application/json")

		// Handle download result
		if !success || err != nil {
			errMsg := "Unknown error"
			if err != nil {
				errMsg = err.Error()
			}

			w.WriteHeader(http.StatusInternalServerError)
			json.NewEncoder(w).Encode(DownloadMediaResponse{
				Success: false,
				Message: fmt.Sprintf("Failed to download media: %s", errMsg),
			})
			return
		}

		// Send successful response
		json.NewEncoder(w).Encode(DownloadMediaResponse{
			Success:  true,
			Message:  fmt.Sprintf("Successfully downloaded %s media", mediaType),
			Filename: filename,
			Path:     path,
		})
	})

	// Start the server

	// Handler for listing chats and groups
	http.HandleFunc("/api/chats", func(w http.ResponseWriter, r *http.Request) {
		chatType := r.URL.Query().Get("type")
		query := r.URL.Query().Get("query")
		limitStr := r.URL.Query().Get("limit")
		limit := 100
		if l, err := strconv.Atoi(limitStr); err == nil && l > 0 && l <= 500 {
			limit = l
		}

		var totalGroups int
		_ = messageStore.db.QueryRow("SELECT count(1) FROM chats WHERE jid LIKE '%@g.us'").Scan(&totalGroups)

		var totalDirect int
		_ = messageStore.db.QueryRow("SELECT count(1) FROM chats WHERE jid LIKE '%@s.whatsapp.net'").Scan(&totalDirect)

		var totalChats int
		_ = messageStore.db.QueryRow("SELECT count(1) FROM chats").Scan(&totalChats)

		sqlQuery := "SELECT jid, COALESCE(name, ''), last_message_time FROM chats WHERE 1=1"
		var args []interface{}
		if chatType == "group" {
			sqlQuery += " AND jid LIKE '%@g.us'"
		} else if chatType == "direct" {
			sqlQuery += " AND jid LIKE '%@s.whatsapp.net'"
		}
		if query != "" {
			sqlQuery += " AND LOWER(name) LIKE LOWER(?)"
			args = append(args, "%"+query+"%")
		}
		sqlQuery += " ORDER BY last_message_time DESC LIMIT ?"
		args = append(args, limit)

		rows, err := messageStore.db.Query(sqlQuery, args...)
		if err != nil {
			http.Error(w, err.Error(), http.StatusInternalServerError)
			return
		}
		defer rows.Close()

		type ChatItem struct {
			JID             string `json:"jid"`
			Name            string `json:"name"`
			LastMessageTime string `json:"last_message_time"`
			IsGroup         bool   `json:"is_group"`
		}
		var chats []ChatItem
		for rows.Next() {
			var c ChatItem
			var name string
			var t sql.NullTime
			if err := rows.Scan(&c.JID, &name, &t); err == nil {
				c.Name = name
				c.IsGroup = strings.HasSuffix(c.JID, "@g.us")
				if t.Valid {
					c.LastMessageTime = t.Time.Format(time.RFC3339)
				}
				chats = append(chats, c)
			}
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":      true,
			"total_chats":  totalChats,
			"total_groups": totalGroups,
			"total_direct": totalDirect,
			"count":        len(chats),
			"chats":        chats,
		})
	})

	// Handler for querying messages
	http.HandleFunc("/api/messages", func(w http.ResponseWriter, r *http.Request) {
		chatJID := r.URL.Query().Get("chat_jid")
		query := r.URL.Query().Get("query")
		limitStr := r.URL.Query().Get("limit")
		limit := 30
		if l, err := strconv.Atoi(limitStr); err == nil && l > 0 && l <= 500 {
			limit = l
		}

		sqlQuery := `SELECT m.id, m.chat_jid, COALESCE(c.name, ''), m.sender, m.content, m.timestamp, m.is_from_me, COALESCE(m.media_type, '')
			FROM messages m
			LEFT JOIN chats c ON m.chat_jid = c.jid
			WHERE 1=1`
		var args []interface{}
		if chatJID != "" {
			sqlQuery += " AND m.chat_jid = ?"
			args = append(args, chatJID)
		}
		if query != "" {
			sqlQuery += " AND LOWER(m.content) LIKE LOWER(?)"
			args = append(args, "%"+query+"%")
		}
		offsetStr := r.URL.Query().Get("offset")
		before := r.URL.Query().Get("before")
		after := r.URL.Query().Get("after")
		offset := 0
		if o, err := strconv.Atoi(offsetStr); err == nil && o >= 0 {
			offset = o
		}
		if before != "" {
			sqlQuery += " AND m.timestamp < ?"
			args = append(args, before)
		}
		if after != "" {
			sqlQuery += " AND m.timestamp > ?"
			args = append(args, after)
		}
		sqlQuery += " ORDER BY m.timestamp DESC LIMIT ? OFFSET ?"
		args = append(args, limit, offset)

		rows, err := messageStore.db.Query(sqlQuery, args...)
		if err != nil {
			http.Error(w, err.Error(), http.StatusInternalServerError)
			return
		}
		defer rows.Close()

		type MsgItem struct {
			ID        string `json:"id"`
			ChatJID   string `json:"chat_jid"`
			ChatName  string `json:"chat_name"`
			Sender    string `json:"sender"`
			Content   string `json:"content"`
			Timestamp string `json:"timestamp"`
			IsFromMe  bool   `json:"is_from_me"`
			MediaType string `json:"media_type"`
		}
		var msgs []MsgItem
		for rows.Next() {
			var m MsgItem
			var t time.Time
			if err := rows.Scan(&m.ID, &m.ChatJID, &m.ChatName, &m.Sender, &m.Content, &t, &m.IsFromMe, &m.MediaType); err == nil {
				m.Timestamp = t.Format(time.RFC3339)
				msgs = append(msgs, m)
			}
		}

		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":  true,
			"count":    len(msgs),
			"messages": msgs,
		})
	})

	// Handler for Chat Presence ("typing...", "recording audio...", "paused")
	type PresenceReq struct {
		ChatJID string `json:"chat_jid"`
		State   string `json:"state"` // "composing", "recording", "paused"
	}
	presenceHandler := func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req PresenceReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid json", http.StatusBadRequest)
			return
		}
		if req.ChatJID == "" {
			http.Error(w, "chat_jid is required", http.StatusBadRequest)
			return
		}
		chatJID, err := types.ParseJID(req.ChatJID)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid chat_jid: %v", err), http.StatusBadRequest)
			return
		}
		state := types.ChatPresenceComposing
		media := types.ChatPresenceMediaText
		switch strings.ToLower(req.State) {
		case "recording":
			state = types.ChatPresenceComposing
			media = types.ChatPresenceMediaAudio
		case "paused", "stop":
			state = types.ChatPresencePaused
		default:
			state = types.ChatPresenceComposing
			media = types.ChatPresenceMediaText
		}
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		err = client.SendChatPresence(ctx, chatJID, state, media)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to send presence: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":  true,
			"chat_jid": req.ChatJID,
			"state":    req.State,
		})
	}
	http.HandleFunc("/api/presence", presenceHandler)
	http.HandleFunc("/presence", presenceHandler)

	// Handler for Mark as Read (Blue Ticks)
	type MarkReadReq struct {
		ChatJID   string `json:"chat_jid"`
		MessageID string `json:"message_id"`
		Sender    string `json:"sender,omitempty"`
	}
	markReadHandler := func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req MarkReadReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid json", http.StatusBadRequest)
			return
		}
		if req.ChatJID == "" || req.MessageID == "" {
			http.Error(w, "chat_jid and message_id are required", http.StatusBadRequest)
			return
		}
		chatJID, err := types.ParseJID(req.ChatJID)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid chat_jid: %v", err), http.StatusBadRequest)
			return
		}
		var senderJID types.JID
		senderStr := req.Sender
		if senderStr == "" {
			_ = messageStore.db.QueryRow("SELECT sender FROM messages WHERE id = ? LIMIT 1", req.MessageID).Scan(&senderStr)
		}
		if senderStr != "" {
			if strings.Contains(senderStr, "@") {
				senderJID, _ = types.ParseJID(senderStr)
			} else if len(senderStr) >= 14 {
				senderJID = types.JID{User: senderStr, Server: "lid"}
			} else {
				senderJID = types.JID{User: senderStr, Server: "s.whatsapp.net"}
			}
		}
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		err = client.MarkRead(ctx, []types.MessageID{types.MessageID(req.MessageID)}, time.Now(), chatJID, senderJID)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to mark read: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":    true,
			"chat_jid":   req.ChatJID,
			"message_id": req.MessageID,
		})
	}
	http.HandleFunc("/api/mark-read", markReadHandler)
	http.HandleFunc("/mark-read", markReadHandler)

	// Handler for Group Info & Member/Participant List
	http.HandleFunc("/api/group/info", func(w http.ResponseWriter, r *http.Request) {
		groupJIDStr := r.URL.Query().Get("group_jid")
		if groupJIDStr == "" {
			http.Error(w, "group_jid is required", http.StatusBadRequest)
			return
		}
		if !strings.Contains(groupJIDStr, "@") {
			groupJIDStr = groupJIDStr + "@g.us"
		}
		groupJID, err := types.ParseJID(groupJIDStr)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid group_jid: %v", err), http.StatusBadRequest)
			return
		}
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		info, err := client.GetGroupInfo(ctx, groupJID)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to get group info: %v", err), http.StatusInternalServerError)
			return
		}
		type ParticipantItem struct {
			JID          string `json:"jid"`
			PhoneNumber  string `json:"phone_number"`
			LID          string `json:"lid"`
			IsAdmin      bool   `json:"is_admin"`
			IsSuperAdmin bool   `json:"is_superadmin"`
			DisplayName  string `json:"display_name,omitempty"`
		}
		var participants []ParticipantItem
		for _, p := range info.Participants {
			participants = append(participants, ParticipantItem{
				JID:          p.JID.String(),
				PhoneNumber:  p.PhoneNumber.String(),
				LID:          p.LID.String(),
				IsAdmin:      p.IsAdmin,
				IsSuperAdmin: p.IsSuperAdmin,
				DisplayName:  p.DisplayName,
			})
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":           true,
			"jid":               info.JID.String(),
			"name":              info.GroupName.Name,
			"topic":             info.GroupTopic.Topic,
			"owner_jid":         info.OwnerJID.String(),
			"participant_count": len(participants),
			"participants":      participants,
		})
	})

	// Handler for setting / getting real-time incoming webhook URL
	http.HandleFunc("/api/webhook/config", func(w http.ResponseWriter, r *http.Request) {
		if r.Method == http.MethodPost {
			var req struct {
				WebhookURL string `json:"webhook_url"`
			}
			if err := json.NewDecoder(r.Body).Decode(&req); err == nil {
				setWebhookURL(req.WebhookURL)
			}
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":     true,
			"webhook_url": getWebhookURL(),
		})
	})

	// Handler for Creating a WhatsApp Group or Community
	type CreateGroupReq struct {
		Name         string   `json:"name"`
		Participants []string `json:"participants"`
		IsCommunity  bool     `json:"is_community,omitempty"`
	}
	http.HandleFunc("/api/group/create", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req CreateGroupReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid json", http.StatusBadRequest)
			return
		}
		if req.Name == "" {
			http.Error(w, "name is required", http.StatusBadRequest)
			return
		}
		var pJIDs []types.JID
		for _, p := range req.Participants {
			p = strings.TrimSpace(p)
			if p == "" {
				continue
			}
			if !strings.Contains(p, "@") {
				p = p + "@s.whatsapp.net"
			}
			jid, err := types.ParseJID(p)
			if err == nil {
				pJIDs = append(pJIDs, jid)
			}
		}
		createReq := whatsmeow.ReqCreateGroup{
			Name:         req.Name,
			Participants: pJIDs,
		}
		if req.IsCommunity {
			createReq.GroupParent = types.GroupParent{IsParent: true}
		}
		ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
		defer cancel()
		info, err := client.CreateGroup(ctx, createReq)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to create group: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":      true,
			"group_jid":    info.JID.String(),
			"name":         info.GroupName.Name,
			"is_community": req.IsCommunity,
		})
	})

	// Handler for Getting Group Invite Link
	http.HandleFunc("/api/group/invite-link", func(w http.ResponseWriter, r *http.Request) {
		groupJIDStr := r.URL.Query().Get("group_jid")
		if groupJIDStr == "" {
			http.Error(w, "group_jid is required", http.StatusBadRequest)
			return
		}
		if !strings.Contains(groupJIDStr, "@") {
			groupJIDStr = groupJIDStr + "@g.us"
		}
		groupJID, err := types.ParseJID(groupJIDStr)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid group_jid: %v", err), http.StatusBadRequest)
			return
		}
		reset := r.URL.Query().Get("reset") == "true"
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		link, err := client.GetGroupInviteLink(ctx, groupJID, reset)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to get invite link: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":     true,
			"group_jid":   groupJIDStr,
			"invite_link": link,
		})
	})

	// Handler for Updating Group Participants (Add, Remove, Promote, Demote)
	type UpdateParticipantsReq struct {
		GroupJID     string   `json:"group_jid"`
		Participants []string `json:"participants"`
		Action       string   `json:"action"` // "add", "remove", "promote", "demote"
	}
	http.HandleFunc("/api/group/participants", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req UpdateParticipantsReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid json", http.StatusBadRequest)
			return
		}
		if req.GroupJID == "" || len(req.Participants) == 0 {
			http.Error(w, "group_jid and participants are required", http.StatusBadRequest)
			return
		}
		groupJIDStr := req.GroupJID
		if !strings.Contains(groupJIDStr, "@") {
			groupJIDStr = groupJIDStr + "@g.us"
		}
		groupJID, err := types.ParseJID(groupJIDStr)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid group_jid: %v", err), http.StatusBadRequest)
			return
		}
		var pJIDs []types.JID
		for _, p := range req.Participants {
			p = strings.TrimSpace(p)
			if p == "" {
				continue
			}
			if !strings.Contains(p, "@") {
				p = p + "@s.whatsapp.net"
			}
			jid, err := types.ParseJID(p)
			if err == nil {
				pJIDs = append(pJIDs, jid)
			}
		}
		var act whatsmeow.ParticipantChange
		switch strings.ToLower(req.Action) {
		case "add":
			act = whatsmeow.ParticipantChangeAdd
		case "remove":
			act = whatsmeow.ParticipantChangeRemove
		case "promote":
			act = whatsmeow.ParticipantChangePromote
		case "demote":
			act = whatsmeow.ParticipantChangeDemote
		default:
			http.Error(w, "action must be 'add', 'remove', 'promote', or 'demote'", http.StatusBadRequest)
			return
		}
		ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
		defer cancel()
		res, err := client.UpdateGroupParticipants(ctx, groupJID, pJIDs, act)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to update participants: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":   true,
			"group_jid": groupJIDStr,
			"action":    req.Action,
			"results":   res,
		})
	})

	// Handler for Changing Group Photo / Icon
	type SetGroupPhotoReq struct {
		GroupJID    string `json:"group_jid"`
		PhotoBase64 string `json:"photo_base64"`
	}
	http.HandleFunc("/api/group/photo", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req SetGroupPhotoReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid json", http.StatusBadRequest)
			return
		}
		if req.GroupJID == "" {
			http.Error(w, "group_jid is required", http.StatusBadRequest)
			return
		}
		groupJIDStr := req.GroupJID
		if !strings.Contains(groupJIDStr, "@") {
			groupJIDStr = groupJIDStr + "@g.us"
		}
		groupJID, err := types.ParseJID(groupJIDStr)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid group_jid: %v", err), http.StatusBadRequest)
			return
		}
		var imgBytes []byte
		if req.PhotoBase64 != "" {
			b64Clean := req.PhotoBase64
			if idx := strings.Index(b64Clean, ","); idx != -1 {
				b64Clean = b64Clean[idx+1:]
			}
			imgBytes, err = base64.StdEncoding.DecodeString(b64Clean)
			if err != nil {
				http.Error(w, fmt.Sprintf("Invalid photo_base64: %v", err), http.StatusBadRequest)
				return
			}
		}
		ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
		defer cancel()
		pictureID, err := client.SetGroupPhoto(ctx, groupJID, imgBytes)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to set group photo: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":    true,
			"group_jid":  groupJIDStr,
			"picture_id": pictureID,
		})
	})

	// Handler for Changing Group Description / Topic
	type SetGroupTopicReq struct {
		GroupJID string `json:"group_jid"`
		Topic    string `json:"topic"`
	}
	http.HandleFunc("/api/group/topic", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req SetGroupTopicReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid json", http.StatusBadRequest)
			return
		}
		if req.GroupJID == "" {
			http.Error(w, "group_jid is required", http.StatusBadRequest)
			return
		}
		groupJIDStr := req.GroupJID
		if !strings.Contains(groupJIDStr, "@") {
			groupJIDStr = groupJIDStr + "@g.us"
		}
		groupJID, err := types.ParseJID(groupJIDStr)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid group_jid: %v", err), http.StatusBadRequest)
			return
		}
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		err = client.SetGroupTopic(ctx, groupJID, "", "", req.Topic)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to set group topic: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":   true,
			"group_jid": groupJIDStr,
			"topic":     req.Topic,
		})
	})

	// Handler for Renaming Group (Subject)
	type SetGroupNameReq struct {
		GroupJID string `json:"group_jid"`
		Name     string `json:"name"`
	}
	http.HandleFunc("/api/group/name", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req SetGroupNameReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid json", http.StatusBadRequest)
			return
		}
		if req.GroupJID == "" || req.Name == "" {
			http.Error(w, "group_jid and name are required", http.StatusBadRequest)
			return
		}
		groupJIDStr := req.GroupJID
		if !strings.Contains(groupJIDStr, "@") {
			groupJIDStr = groupJIDStr + "@g.us"
		}
		groupJID, err := types.ParseJID(groupJIDStr)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid group_jid: %v", err), http.StatusBadRequest)
			return
		}
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		err = client.SetGroupName(ctx, groupJID, req.Name)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to set group name: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":   true,
			"group_jid": groupJIDStr,
			"name":      req.Name,
		})
	})

	// Handler for Linking Group to Community
	type LinkCommunityReq struct {
		CommunityJID string `json:"community_jid"`
		GroupJID     string `json:"group_jid"`
	}

	// Handler for Revoking/Deleting a message (for everyone or admin delete in group)
	type DeleteMsgReq struct {
		ChatJID   string `json:"chat_jid"`
		MessageID string `json:"message_id"`
		SenderJID string `json:"sender_jid,omitempty"`
	}
	http.HandleFunc("/api/message/delete", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req DeleteMsgReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid json", http.StatusBadRequest)
			return
		}
		if req.ChatJID == "" || req.MessageID == "" {
			http.Error(w, "chat_jid and message_id required", http.StatusBadRequest)
			return
		}
		chat, err := types.ParseJID(req.ChatJID)
		if err != nil {
			http.Error(w, "invalid chat_jid: "+err.Error(), http.StatusBadRequest)
			return
		}
		sender := types.EmptyJID
		if req.SenderJID != "" {
			if s, err := types.ParseJID(req.SenderJID); err == nil {
				sender = s
			}
		}
		revokeMsg := client.BuildRevoke(chat, sender, req.MessageID)
		resp, err := client.SendMessage(context.Background(), chat, revokeMsg)
		if err != nil {
			fmt.Printf("Failed to delete/revoke message %s in %s: %v", req.MessageID, req.ChatJID, err)
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusInternalServerError)
			json.NewEncoder(w).Encode(map[string]interface{}{"success": false, "error": err.Error()})
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":    true,
			"chat_jid":   req.ChatJID,
			"message_id": req.MessageID,
			"timestamp":  resp.Timestamp,
		})
	})

	// Handler for forwarding a stored message to another chat, group, or channel
	forwardHandler := func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req ForwardMessageRequest
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid request format", http.StatusBadRequest)
			return
		}
		if req.SourceChatJID == "" || req.MessageID == "" || req.TargetJID == "" {
			http.Error(w, "source_chat_jid, message_id and target_jid are required", http.StatusBadRequest)
			return
		}
		success, message := forwardStoredMessage(client, messageStore, req)
		w.Header().Set("Content-Type", "application/json")
		if !success {
			if strings.Contains(message, "not found") {
				w.WriteHeader(http.StatusNotFound)
			} else {
				w.WriteHeader(http.StatusInternalServerError)
			}
		}
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success": success,
			"message": message,
		})
	}
	http.HandleFunc("/api/message/forward", forwardHandler)
	http.HandleFunc("/message/forward", forwardHandler)

	// Handler for Blocking / Unblocking a contact
	type BlockUserReq struct {
		JID    string `json:"jid"`
		Action string `json:"action"` // "block" or "unblock"
	}
	http.HandleFunc("/api/user/block", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req BlockUserReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid json", http.StatusBadRequest)
			return
		}
		if req.JID == "" {
			http.Error(w, "jid required", http.StatusBadRequest)
			return
		}
		targetJID, err := types.ParseJID(req.JID)
		if err != nil {
			http.Error(w, "invalid jid: "+err.Error(), http.StatusBadRequest)
			return
		}
		action := events.BlocklistChangeActionBlock
		if req.Action == "unblock" {
			action = events.BlocklistChangeActionUnblock
		}
		blocklist, err := client.UpdateBlocklist(context.Background(), targetJID, action, "")
		if err != nil {
			fmt.Printf("Failed to update blocklist for %s (%s): %v", req.JID, req.Action, err)
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(http.StatusInternalServerError)
			json.NewEncoder(w).Encode(map[string]interface{}{"success": false, "error": err.Error()})
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":   true,
			"jid":       req.JID,
			"action":    req.Action,
			"blocklist": blocklist,
		})
	})

	http.HandleFunc("/api/community/link", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req LinkCommunityReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid json", http.StatusBadRequest)
			return
		}
		cStr := req.CommunityJID
		if !strings.Contains(cStr, "@") {
			cStr = cStr + "@g.us"
		}
		gStr := req.GroupJID
		if !strings.Contains(gStr, "@") {
			gStr = gStr + "@g.us"
		}
		cJID, err := types.ParseJID(cStr)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid community_jid: %v", err), http.StatusBadRequest)
			return
		}
		gJID, err := types.ParseJID(gStr)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid group_jid: %v", err), http.StatusBadRequest)
			return
		}
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		err = client.LinkGroup(ctx, cJID, gJID)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to link group to community: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":       true,
			"community_jid": cStr,
			"group_jid":     gStr,
		})
	})

	// Handler for Unlinking Group from Community
	type UnlinkCommunityReq struct {
		CommunityJID string `json:"community_jid"`
		GroupJID     string `json:"group_jid"`
	}
	http.HandleFunc("/api/community/unlink", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodPost {
			http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
			return
		}
		var req UnlinkCommunityReq
		if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
			http.Error(w, "Invalid json", http.StatusBadRequest)
			return
		}
		cStr := req.CommunityJID
		if !strings.Contains(cStr, "@") {
			cStr = cStr + "@g.us"
		}
		gStr := req.GroupJID
		if !strings.Contains(gStr, "@") {
			gStr = gStr + "@g.us"
		}
		cJID, err := types.ParseJID(cStr)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid community_jid: %v", err), http.StatusBadRequest)
			return
		}
		gJID, err := types.ParseJID(gStr)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid group_jid: %v", err), http.StatusBadRequest)
			return
		}
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		err = client.UnlinkGroup(ctx, cJID, gJID)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to unlink group from community: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":       true,
			"community_jid": cStr,
			"group_jid":     gStr,
		})
	})

	// Handler for Listing Community Subgroups
	http.HandleFunc("/api/community/subgroups", func(w http.ResponseWriter, r *http.Request) {
		communityJIDStr := r.URL.Query().Get("community_jid")
		if communityJIDStr == "" {
			http.Error(w, "community_jid is required", http.StatusBadRequest)
			return
		}
		if !strings.Contains(communityJIDStr, "@") {
			communityJIDStr = communityJIDStr + "@g.us"
		}
		cJID, err := types.ParseJID(communityJIDStr)
		if err != nil {
			http.Error(w, fmt.Sprintf("Invalid community_jid: %v", err), http.StatusBadRequest)
			return
		}
		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
		defer cancel()
		subGroups, err := client.GetSubGroups(ctx, cJID)
		if err != nil {
			http.Error(w, fmt.Sprintf("Failed to get community subgroups: %v", err), http.StatusInternalServerError)
			return
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]interface{}{
			"success":       true,
			"community_jid": communityJIDStr,
			"subgroups":     subGroups,
		})
	})

	serverAddr := fmt.Sprintf(":%d", port)
	fmt.Printf("Starting REST API server on %s...\n", serverAddr)

	// Run server in a goroutine so it doesn't block
	go func() {
		if err := http.ListenAndServe(serverAddr, nil); err != nil {
			fmt.Printf("REST API server error: %v\n", err)
		}
	}()
}

func main() {
	// Set up logger
	logger := waLog.Stdout("Client", "INFO", true)
	logger.Infof("Starting WhatsApp client...")

	// Create database connection for storing session data
	dbLog := waLog.Stdout("Database", "INFO", true)

	// Create directory for database if it doesn't exist
	if err := os.MkdirAll("store", 0755); err != nil {
		fmt.Printf("Failed to create store directory: %v", err)
		return
	}

	container, err := sqlstore.New(context.Background(), "sqlite3", "file:store/whatsapp.db?_foreign_keys=on", dbLog)
	if err != nil {
		fmt.Printf("Failed to connect to database: %v", err)
		return
	}

	// Get device store - This contains session information
	deviceStore, err := container.GetFirstDevice(context.Background())
	if err != nil {
		if err == sql.ErrNoRows {
			// No device exists, create one
			deviceStore = container.NewDevice()
			logger.Infof("Created new device")
		} else {
			fmt.Printf("Failed to get device: %v", err)
			return
		}
	}

	// Create client instance
	client := whatsmeow.NewClient(deviceStore, logger)
	if client == nil {
		fmt.Printf("Failed to create WhatsApp client")
		return
	}

	// Initialize message store
	messageStore, err := NewMessageStore()
	if err != nil {
		fmt.Printf("Failed to initialize message store: %v", err)
		return
	}
	defer messageStore.Close()

	// Start REST API server immediately so port 8080 (or PORT env) and web UI are accessible
	port := 8080
	if pStr := os.Getenv("PORT"); pStr != "" {
		if p, err := strconv.Atoi(pStr); err == nil && p > 0 {
			port = p
		}
	}
	startRESTServer(client, messageStore, port)

	// Setup event handling for messages and history sync
	client.AddEventHandler(func(evt interface{}) {
		switch v := evt.(type) {
		case *events.Message:
			// Process regular messages
			handleMessage(client, messageStore, v, logger)

		case *events.GroupInfo:
			// Real-time group join/leave events for auto-moderation / welcome bots
			if len(v.Join) > 0 {
				joinedUsers := make([]string, len(v.Join))
				for i, u := range v.Join {
					joinedUsers[i] = u.String()
				}
				logger.Infof("🔔 Group Join Event: Group=%s JoinedUsers=%v Reason=%s", v.JID.String(), joinedUsers, v.JoinReason)
				dispatchWebhook(map[string]interface{}{
					"event":       "group_participant_join",
					"group_jid":   v.JID.String(),
					"users":       joinedUsers,
					"join_reason": v.JoinReason,
					"timestamp":   v.Timestamp.Format(time.RFC3339),
				})
			}
			if len(v.Leave) > 0 {
				leftUsers := make([]string, len(v.Leave))
				for i, u := range v.Leave {
					leftUsers[i] = u.String()
				}
				logger.Infof("🔔 Group Leave Event: Group=%s LeftUsers=%v", v.JID.String(), leftUsers)
				dispatchWebhook(map[string]interface{}{
					"event":     "group_participant_leave",
					"group_jid": v.JID.String(),
					"users":     leftUsers,
					"timestamp": v.Timestamp.Format(time.RFC3339),
				})
			}

		case *events.HistorySync:
			// Process history sync events
			handleHistorySync(client, messageStore, v, logger)

		case *events.Connected:
			setQRState("", false, "connected", "")
			logger.Infof("Connected to WhatsApp")

		case *events.LoggedOut:
			logger.Warnf("Device logged out (%s), starting fresh QR pairing to allow re-login", v.Reason.String())
			setQRState("", false, "logged_out", v.Reason.String())
			go func() {
				time.Sleep(500 * time.Millisecond)
				startQRPairing(client, logger, true)
			}()
		}
	})

	// Connect to WhatsApp
	if client.Store.ID == nil {
		// No ID stored, this is a new client, need to pair with phone
		startQRPairing(client, logger, false)
	} else {
		// Already logged in, just connect
		err = client.Connect()
		if err != nil {
			fmt.Printf("Failed to connect: %v", err)
		}
	}

	// Wait a moment for initial handshake
	time.Sleep(2 * time.Second)
	if client.IsConnected() {
		fmt.Println("\nConnected to WhatsApp!")
	} else {
		fmt.Println("\nWaiting for QR scan... Port 8080 web UI is ready.")
	}

	fmt.Println("\n✓ Connected to WhatsApp! Type 'help' for commands.")

	// REST API server already running

	// Create a channel to keep the main goroutine alive
	exitChan := make(chan os.Signal, 1)
	signal.Notify(exitChan, syscall.SIGINT, syscall.SIGTERM)

	fmt.Println("REST server is running. Press Ctrl+C to disconnect and exit.")

	// Wait for termination signal
	<-exitChan

	fmt.Println("Disconnecting...")
	// Disconnect client
	client.Disconnect()
}

// GetChatName determines the appropriate name for a chat based on JID and other info
func GetChatName(client *whatsmeow.Client, messageStore *MessageStore, jid types.JID, chatJID string, conversation interface{}, sender string, logger waLog.Logger) string {
	// First, check if chat already exists in database with a name
	var existingName string
	err := messageStore.db.QueryRow("SELECT name FROM chats WHERE jid = ?", chatJID).Scan(&existingName)
	if err == nil && existingName != "" {
		// Chat exists with a name, use that
		logger.Infof("Using existing chat name for %s: %s", chatJID, existingName)
		return existingName
	}

	// Need to determine chat name
	var name string

	if jid.Server == "g.us" {
		// This is a group chat
		logger.Infof("Getting name for group: %s", chatJID)

		// Use conversation data if provided (from history sync)
		if conversation != nil {
			// Extract name from conversation if available
			// This uses type assertions to handle different possible types
			var displayName, convName *string
			// Try to extract the fields we care about regardless of the exact type
			v := reflect.ValueOf(conversation)
			if v.Kind() == reflect.Ptr && !v.IsNil() {
				v = v.Elem()

				// Try to find DisplayName field
				if displayNameField := v.FieldByName("DisplayName"); displayNameField.IsValid() && displayNameField.Kind() == reflect.Ptr && !displayNameField.IsNil() {
					dn := displayNameField.Elem().String()
					displayName = &dn
				}

				// Try to find Name field
				if nameField := v.FieldByName("Name"); nameField.IsValid() && nameField.Kind() == reflect.Ptr && !nameField.IsNil() {
					n := nameField.Elem().String()
					convName = &n
				}
			}

			// Use the name we found
			if displayName != nil && *displayName != "" {
				name = *displayName
			} else if convName != nil && *convName != "" {
				name = *convName
			}
		}

		// If we didn't get a name, try group info
		if name == "" {
			groupInfo, err := client.GetGroupInfo(context.Background(), jid)
			if err == nil && groupInfo.Name != "" {
				name = groupInfo.Name
			} else {
				// Fallback name for groups
				name = fmt.Sprintf("Group %s", jid.User)
			}
		}

		logger.Infof("Using group name: %s", name)
	} else {
		// This is an individual contact
		logger.Infof("Getting name for contact: %s", chatJID)

		// Just use contact info (full name)
		contact, err := client.Store.Contacts.GetContact(context.Background(), jid)
		if err == nil && contact.FullName != "" {
			name = contact.FullName
		} else if sender != "" {
			// Fallback to sender
			name = sender
		} else {
			// Last fallback to JID
			name = jid.User
		}

		logger.Infof("Using contact name: %s", name)
	}

	return name
}

// Handle history sync events
func handleHistorySync(client *whatsmeow.Client, messageStore *MessageStore, historySync *events.HistorySync, logger waLog.Logger) {
	fmt.Printf("Received history sync event with %d conversations\n", len(historySync.Data.Conversations))

	syncedCount := 0
	for _, conversation := range historySync.Data.Conversations {
		// Parse JID from the conversation
		if conversation.ID == nil {
			continue
		}

		chatJID := *conversation.ID

		// Try to parse the JID
		jid, err := types.ParseJID(chatJID)
		if err != nil {
			logger.Warnf("Failed to parse JID %s: %v", chatJID, err)
			continue
		}

		// Get appropriate chat name by passing the history sync conversation directly
		name := GetChatName(client, messageStore, jid, chatJID, conversation, "", logger)

		// Process messages
		messages := conversation.Messages
		if len(messages) > 0 {
			// Update chat with latest message timestamp
			latestMsg := messages[0]
			if latestMsg == nil || latestMsg.Message == nil {
				continue
			}

			// Get timestamp from message info
			timestamp := time.Time{}
			if ts := latestMsg.Message.GetMessageTimestamp(); ts != 0 {
				timestamp = time.Unix(int64(ts), 0)
			} else {
				continue
			}

			messageStore.StoreChat(chatJID, name, timestamp)

			// Store messages
			for _, msg := range messages {
				if msg == nil || msg.Message == nil {
					continue
				}

				// Extract text content
				var content string
				if msg.Message.Message != nil {
					if conv := msg.Message.Message.GetConversation(); conv != "" {
						content = conv
					} else if ext := msg.Message.Message.GetExtendedTextMessage(); ext != nil {
						content = ext.GetText()
					}
				}

				// Extract media info
				var mediaType, filename, url string
				var mediaKey, fileSHA256, fileEncSHA256 []byte
				var fileLength uint64

				if msg.Message.Message != nil {
					mediaType, filename, url, mediaKey, fileSHA256, fileEncSHA256, fileLength = extractMediaInfo(msg.Message.Message)
				}

				// Log the message content for debugging
				logger.Infof("Message content: %v, Media Type: %v", content, mediaType)

				// Skip messages with no content and no media
				if content == "" && mediaType == "" {
					continue
				}

				// Determine sender
				var sender string
				isFromMe := false
				if msg.Message.Key != nil {
					if msg.Message.Key.FromMe != nil {
						isFromMe = *msg.Message.Key.FromMe
					}
					if !isFromMe && msg.Message.Key.Participant != nil && *msg.Message.Key.Participant != "" {
						sender = *msg.Message.Key.Participant
					} else if isFromMe {
						sender = client.Store.ID.User
					} else {
						sender = jid.User
					}
				} else {
					sender = jid.User
				}

				// Store message
				msgID := ""
				if msg.Message.Key != nil && msg.Message.Key.ID != nil {
					msgID = *msg.Message.Key.ID
				}

				// Get message timestamp
				timestamp := time.Time{}
				if ts := msg.Message.GetMessageTimestamp(); ts != 0 {
					timestamp = time.Unix(int64(ts), 0)
				} else {
					continue
				}

				err = messageStore.StoreMessage(
					msgID,
					chatJID,
					sender,
					content,
					timestamp,
					isFromMe,
					mediaType,
					filename,
					url,
					mediaKey,
					fileSHA256,
					fileEncSHA256,
					fileLength,
				)
				if err != nil {
					logger.Warnf("Failed to store history message: %v", err)
				} else {
					syncedCount++
					// Log successful message storage
					if mediaType != "" {
						logger.Infof("Stored message: [%s] %s -> %s: [%s: %s] %s",
							timestamp.Format("2006-01-02 15:04:05"), sender, chatJID, mediaType, filename, content)
					} else {
						logger.Infof("Stored message: [%s] %s -> %s: %s",
							timestamp.Format("2006-01-02 15:04:05"), sender, chatJID, content)
					}
				}
			}
		}
	}

	fmt.Printf("History sync complete. Stored %d messages.\n", syncedCount)
}

// Request history sync from the server
func requestHistorySync(client *whatsmeow.Client) {
	if client == nil {
		fmt.Println("Client is not initialized. Cannot request history sync.")
		return
	}

	if !client.IsConnected() {
		fmt.Println("Client is not connected. Please ensure you are connected to WhatsApp first.")
		return
	}

	if client.Store.ID == nil {
		fmt.Println("Client is not logged in. Please scan the QR code first.")
		return
	}

	// Build and send a history sync request
	historyMsg := client.BuildHistorySyncRequest(nil, 100)
	if historyMsg == nil {
		fmt.Println("Failed to build history sync request.")
		return
	}

	_, err := client.SendMessage(context.Background(), types.JID{
		Server: "s.whatsapp.net",
		User:   "status",
	}, historyMsg)

	if err != nil {
		fmt.Printf("Failed to request history sync: %v\n", err)
	} else {
		fmt.Println("History sync requested. Waiting for server response...")
	}
}

// analyzeOggOpus tries to extract duration and generate a simple waveform from an Ogg Opus file
func analyzeOggOpus(data []byte) (duration uint32, waveform []byte, err error) {
	// Try to detect if this is a valid Ogg file by checking for the "OggS" signature
	// at the beginning of the file
	if len(data) < 4 || string(data[0:4]) != "OggS" {
		return 0, nil, fmt.Errorf("not a valid Ogg file (missing OggS signature)")
	}

	// Parse Ogg pages to find the last page with a valid granule position
	var lastGranule uint64
	var sampleRate uint32 = 48000 // Default Opus sample rate
	var preSkip uint16 = 0
	var foundOpusHead bool

	// Scan through the file looking for Ogg pages
	for i := 0; i < len(data); {
		// Check if we have enough data to read Ogg page header
		if i+27 >= len(data) {
			break
		}

		// Verify Ogg page signature
		if string(data[i:i+4]) != "OggS" {
			// Skip until next potential page
			i++
			continue
		}

		// Extract header fields
		granulePos := binary.LittleEndian.Uint64(data[i+6 : i+14])
		pageSeqNum := binary.LittleEndian.Uint32(data[i+18 : i+22])
		numSegments := int(data[i+26])

		// Extract segment table
		if i+27+numSegments >= len(data) {
			break
		}
		segmentTable := data[i+27 : i+27+numSegments]

		// Calculate page size
		pageSize := 27 + numSegments
		for _, segLen := range segmentTable {
			pageSize += int(segLen)
		}

		// Check if we're looking at an OpusHead packet (should be in first few pages)
		if !foundOpusHead && pageSeqNum <= 1 {
			// Look for "OpusHead" marker in this page
			pageData := data[i : i+pageSize]
			headPos := bytes.Index(pageData, []byte("OpusHead"))
			if headPos >= 0 && headPos+12 < len(pageData) {
				// Found OpusHead, extract sample rate and pre-skip
				// OpusHead format: Magic(8) + Version(1) + Channels(1) + PreSkip(2) + SampleRate(4) + ...
				headPos += 8 // Skip "OpusHead" marker
				// PreSkip is 2 bytes at offset 10
				if headPos+12 <= len(pageData) {
					preSkip = binary.LittleEndian.Uint16(pageData[headPos+10 : headPos+12])
					sampleRate = binary.LittleEndian.Uint32(pageData[headPos+12 : headPos+16])
					foundOpusHead = true
					fmt.Printf("Found OpusHead: sampleRate=%d, preSkip=%d\n", sampleRate, preSkip)
				}
			}
		}

		// Keep track of last valid granule position
		if granulePos != 0 {
			lastGranule = granulePos
		}

		// Move to next page
		i += pageSize
	}

	if !foundOpusHead {
		fmt.Println("Warning: OpusHead not found, using default values")
	}

	// Calculate duration based on granule position
	if lastGranule > 0 {
		// Formula for duration: (lastGranule - preSkip) / sampleRate
		durationSeconds := float64(lastGranule-uint64(preSkip)) / float64(sampleRate)
		duration = uint32(math.Ceil(durationSeconds))
		fmt.Printf("Calculated Opus duration from granule: %f seconds (lastGranule=%d)\n",
			durationSeconds, lastGranule)
	} else {
		// Fallback to rough estimation if granule position not found
		fmt.Println("Warning: No valid granule position found, using estimation")
		durationEstimate := float64(len(data)) / 2000.0 // Very rough approximation
		duration = uint32(durationEstimate)
	}

	// Make sure we have a reasonable duration (at least 1 second, at most 300 seconds)
	if duration < 1 {
		duration = 1
	} else if duration > 300 {
		duration = 300
	}

	// Generate waveform
	waveform = placeholderWaveform(duration)

	fmt.Printf("Ogg Opus analysis: size=%d bytes, calculated duration=%d sec, waveform=%d bytes\n",
		len(data), duration, len(waveform))

	return duration, waveform, nil
}

// min returns the smaller of x or y
func min(x, y int) int {
	if x < y {
		return x
	}
	return y
}

// placeholderWaveform generates a synthetic waveform for WhatsApp voice messages
// that appears natural with some variability based on the duration
func placeholderWaveform(duration uint32) []byte {
	// WhatsApp expects a 64-byte waveform for voice messages
	const waveformLength = 64
	waveform := make([]byte, waveformLength)

	// Seed the random number generator for consistent results with the same duration
	rand.Seed(int64(duration))

	// Create a more natural looking waveform with some patterns and variability
	// rather than completely random values

	// Base amplitude and frequency - longer messages get faster frequency
	baseAmplitude := 35.0
	frequencyFactor := float64(min(int(duration), 120)) / 30.0

	for i := range waveform {
		// Position in the waveform (normalized 0-1)
		pos := float64(i) / float64(waveformLength)

		// Create a wave pattern with some randomness
		// Use multiple sine waves of different frequencies for more natural look
		val := baseAmplitude * math.Sin(pos*math.Pi*frequencyFactor*8)
		val += (baseAmplitude / 2) * math.Sin(pos*math.Pi*frequencyFactor*16)

		// Add some randomness to make it look more natural
		val += (rand.Float64() - 0.5) * 15

		// Add some fade-in and fade-out effects
		fadeInOut := math.Sin(pos * math.Pi)
		val = val * (0.7 + 0.3*fadeInOut)

		// Center around 50 (typical voice baseline)
		val = val + 50

		// Ensure values stay within WhatsApp's expected range (0-100)
		if val < 0 {
			val = 0
		} else if val > 100 {
			val = 100
		}

		waveform[i] = byte(val)
	}

	return waveform
}
